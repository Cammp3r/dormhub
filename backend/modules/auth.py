"""Реєстрація, вхід за email і паролем, вихід, відновлення пароля."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field

from backend import database as db
from backend.common import send_email
from backend.config import settings
from backend.deps import CurrentUserDep, conflict
from backend.modules.me import build_me
from backend.security import (
    hash_password,
    login_limiter,
    new_token,
    reset_limiter,
    token_hash,
    validate_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    phone: str | None = Field(default=None, max_length=20)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=1, max_length=128)


class DemoLoginIn(BaseModel):
    role: str = Field(pattern="^(resident|staff|applicant|technician|admin)$")


DEMO_ACCOUNTS = {
    "resident": "olena.demo@gurtom.app",
    "staff": "komendant.demo@gurtom.app",
    "applicant": "maksym.demo@gurtom.app",
    "technician": "tekhnik.demo@gurtom.app",
    "admin": "admin.demo@gurtom.app",
}


def _clean_name(value: str, label: str) -> str:
    value = " ".join(value.split())
    if not value:
        raise ValueError(f"{label}: заповніть поле")
    return value


def _create_session(user_id: int, request: Request) -> str:
    token = new_token()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours)
    db.execute(
        "INSERT INTO api_sessions (token_hash, user_id, expires_at, user_agent) "
        "VALUES (%s, %s, %s, %s)",
        (token_hash(token), user_id, expires_at, (request.headers.get("user-agent") or "")[:300]),
    )
    db.execute("UPDATE users SET last_login_at = now() WHERE user_id = %s", (user_id,))
    return token


def _session_response(user_id: int, request: Request) -> dict:
    with db.transaction():
        token = _create_session(user_id, request)
        return {"access_token": token, "token_type": "bearer", "me": build_me(user_id)}


@router.post("/register", status_code=201)
def register(payload: RegisterIn, request: Request):
    validate_password(payload.password)
    email = payload.email.lower()
    first_name = _clean_name(payload.first_name, "Ім'я")
    last_name = _clean_name(payload.last_name, "Прізвище")
    with db.transaction():
        if db.fetch_val("SELECT 1 FROM users WHERE lower(email) = %s", (email,)):
            raise conflict("Акаунт із таким email уже існує. Увійдіть або відновіть пароль.")
        user_id = db.fetch_val(
            """
            INSERT INTO users (first_name, last_name, email, phone, password_hash)
            VALUES (%s, %s, %s, %s, %s) RETURNING user_id
            """,
            (first_name, last_name, email, payload.phone or None, hash_password(payload.password)),
        )
        db.execute("INSERT INTO students (user_id) VALUES (%s)", (user_id,))
        return _session_response(user_id, request)


@router.post("/login")
def login(payload: LoginIn, request: Request):
    email = payload.email.lower()
    client = request.client.host if request.client else "?"
    key = f"{email}|{client}"
    if login_limiter.blocked(key):
        raise HTTPException(429, "Забагато спроб входу. Спробуйте за 15 хвилин.")
    user = db.fetch_one(
        "SELECT user_id, password_hash, status FROM users WHERE lower(email) = %s",
        (email,),
    )
    if user is None or not verify_password(user["password_hash"], payload.password):
        login_limiter.hit(key)
        raise HTTPException(401, "Невірний email або пароль")
    if user["status"] != "active":
        raise HTTPException(403, "Акаунт заблоковано. Зверніться до адміністрації.")
    login_limiter.reset(key)
    return _session_response(user["user_id"], request)


@router.post("/demo-login")
def demo_login(payload: DemoLoginIn, request: Request):
    """Швидкий вхід у демо-акаунти. Працює лише з DEMO_MODE=true."""
    if not settings.demo_mode:
        raise HTTPException(404, "Not Found")
    user_id = db.fetch_val(
        "SELECT user_id FROM users WHERE email = %s AND status = 'active'",
        (DEMO_ACCOUNTS[payload.role],),
    )
    if user_id is None:
        raise HTTPException(404, "Демо-акаунт не знайдено. Запустіть seed_demo.py")
    return _session_response(user_id, request)


@router.get("/config")
def public_config():
    return {"app_name": settings.app_name, "demo_mode": settings.demo_mode}


@router.post("/logout", status_code=204)
def logout(user: CurrentUserDep):
    db.execute(
        "UPDATE api_sessions SET revoked_at = now() WHERE token_hash = %s AND revoked_at IS NULL",
        (user.token_hash,),
    )


@router.post("/logout-all", status_code=204)
def logout_all(user: CurrentUserDep):
    db.execute(
        "UPDATE api_sessions SET revoked_at = now() WHERE user_id = %s AND revoked_at IS NULL",
        (user.user_id,),
    )


@router.post("/forgot-password", status_code=204)
def forgot_password(payload: ForgotIn, request: Request):
    """Завжди відповідає 204, щоб не розкривати, чи існує акаунт."""
    email = payload.email.lower()
    client = request.client.host if request.client else "?"
    if reset_limiter.blocked(client):
        return
    reset_limiter.hit(client)
    user_id = db.fetch_val(
        "SELECT user_id FROM users WHERE lower(email) = %s AND status = 'active'", (email,)
    )
    if user_id is None:
        return
    token = new_token()
    db.execute(
        "INSERT INTO password_resets (token_hash, user_id, expires_at) "
        "VALUES (%s, %s, now() + interval '1 hour')",
        (token_hash(token), user_id),
    )
    link = f"{settings.app_url}/reset-password?token={token}"
    send_email(
        email,
        f"{settings.app_name}: відновлення пароля",
        f"Щоб задати новий пароль, перейдіть за посиланням (діє 1 годину):\n{link}\n\n"
        "Якщо ви не просили відновлення, просто проігноруйте цей лист.",
    )


@router.post("/reset-password", status_code=204)
def reset_password(payload: ResetIn):
    validate_password(payload.password)
    with db.transaction():
        row = db.fetch_one(
            """
            UPDATE password_resets SET used_at = now()
            WHERE token_hash = %s AND used_at IS NULL AND expires_at > now()
            RETURNING user_id
            """,
            (token_hash(payload.token),),
        )
        if row is None:
            raise HTTPException(400, "Посилання недійсне або застаріло. Запросіть нове.")
        db.execute(
            "UPDATE users SET password_hash = %s WHERE user_id = %s",
            (hash_password(payload.password), row["user_id"]),
        )
        db.execute(
            "UPDATE api_sessions SET revoked_at = now() WHERE user_id = %s AND revoked_at IS NULL",
            (row["user_id"],),
        )

"""Профіль поточного користувача, його ролі, проживання та сповіщення."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import media_url
from backend.deps import CurrentUserDep, load_user
from backend.security import hash_password, validate_password, verify_password

router = APIRouter(prefix="/api/me", tags=["me"])


def build_me(user_id: int) -> dict:
    user = load_user(user_id)
    profile = db.fetch_one(
        """
        SELECT u.user_id, u.email, u.first_name, u.last_name, u.phone, u.date_of_birth,
               u.university, u.faculty, u.study_year, u.home_city,
               u.emergency_contact_name, u.emergency_contact_phone, u.locale,
               m.storage_key AS avatar_key
        FROM users u LEFT JOIN media m ON m.media_id = u.avatar_media_id
        WHERE u.user_id = %s
        """,
        (user_id,),
    )
    profile["avatar_url"] = media_url(profile.pop("avatar_key"))
    staff_properties = []
    work_ids = sorted(user.manage_property_ids | user.tech_property_ids)
    if work_ids:
        staff_properties = db.fetch_all(
            "SELECT property_id, name, city FROM properties WHERE property_id = ANY(%s) ORDER BY name",
            (work_ids,),
        )
        for item in staff_properties:
            item["role"] = "staff" if item["property_id"] in user.manage_property_ids else "technician"
    residency = None
    if user.residency:
        residency = dict(user.residency.__dict__)
    return {
        "user": profile,
        "residency": residency,
        "staff_properties": staff_properties,
        "is_superadmin": user.is_superadmin,
    }


class ProfileIn(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    phone: str | None = Field(default=None, max_length=20)
    university: str | None = Field(default=None, max_length=200)
    faculty: str | None = Field(default=None, max_length=200)
    study_year: int | None = Field(default=None, ge=1, le=7)
    home_city: str | None = Field(default=None, max_length=100)
    emergency_contact_name: str | None = Field(default=None, max_length=100)
    emergency_contact_phone: str | None = Field(default=None, max_length=20)
    avatar_media_id: int | None = None


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


def _blank_to_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


@router.get("")
def get_me(user: CurrentUserDep):
    return build_me(user.user_id)


@router.patch("")
def update_me(payload: ProfileIn, user: CurrentUserDep):
    data = {key: _blank_to_none(value) for key, value in payload.model_dump().items()}
    if not data["first_name"] or not data["last_name"]:
        raise ValueError("Ім'я та прізвище обов'язкові")
    with db.transaction():
        if data["avatar_media_id"] is not None and not db.fetch_val(
            "SELECT 1 FROM media WHERE media_id = %s AND uploaded_by = %s",
            (data["avatar_media_id"], user.user_id),
        ):
            raise ValueError("Фото не знайдено")
        db.execute(
            """
            UPDATE users SET first_name = %(first_name)s, last_name = %(last_name)s,
                   phone = %(phone)s, university = %(university)s, faculty = %(faculty)s,
                   study_year = %(study_year)s, home_city = %(home_city)s,
                   emergency_contact_name = %(emergency_contact_name)s,
                   emergency_contact_phone = %(emergency_contact_phone)s,
                   avatar_media_id = %(avatar_media_id)s
            WHERE user_id = %(user_id)s
            """,
            {**data, "user_id": user.user_id},
        )
        return build_me(user.user_id)


@router.post("/password", status_code=204)
def change_password(payload: PasswordIn, user: CurrentUserDep):
    validate_password(payload.new_password)
    current_hash = db.fetch_val("SELECT password_hash FROM users WHERE user_id = %s", (user.user_id,))
    if not verify_password(current_hash, payload.current_password):
        raise HTTPException(400, "Поточний пароль невірний")
    with db.transaction():
        db.execute(
            "UPDATE users SET password_hash = %s WHERE user_id = %s",
            (hash_password(payload.new_password), user.user_id),
        )
        # Інші пристрої виходять з акаунта, поточна сесія лишається.
        db.execute(
            "UPDATE api_sessions SET revoked_at = now() "
            "WHERE user_id = %s AND token_hash <> %s AND revoked_at IS NULL",
            (user.user_id, user.token_hash),
        )


@router.get("/notifications")
def notifications(user: CurrentUserDep, limit: int = 30, before_id: int | None = None):
    limit = max(1, min(limit, 100))
    items = db.fetch_all(
        """
        SELECT notification_id, kind, title, body, link, created_at, read_at
        FROM notifications
        WHERE user_id = %s AND (%s::bigint IS NULL OR notification_id < %s::bigint)
        ORDER BY notification_id DESC LIMIT %s
        """,
        (user.user_id, before_id, before_id, limit),
    )
    unread = db.fetch_val(
        "SELECT count(*) FROM notifications WHERE user_id = %s AND read_at IS NULL", (user.user_id,)
    )
    return {"items": items, "unread": unread}


@router.post("/notifications/read", status_code=204)
def mark_notifications_read(user: CurrentUserDep, notification_id: int | None = None):
    db.execute(
        """
        UPDATE notifications SET read_at = now()
        WHERE user_id = %s AND read_at IS NULL
          AND (%s::bigint IS NULL OR notification_id = %s::bigint)
        """,
        (user.user_id, notification_id, notification_id),
    )

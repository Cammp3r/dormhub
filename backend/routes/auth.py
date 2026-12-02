import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends

from backend import repository
from backend.dependencies import current_session, execute_as
from backend.schemas import LoginRequest, LoginResponse


router = APIRouter(prefix="/auth", tags=["authentication"])
SESSION_LIFETIME = timedelta(
    hours=int(os.environ.get("API_SESSION_TTL_HOURS", "8"))
)


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest):
    user = repository.login(payload.first_name, payload.last_name)
    access_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(access_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + SESSION_LIFETIME
    repository.create_api_session(token_hash, user["user_id"], expires_at)
    return {
        "access_token": access_token,
        "user": user,
    }


@router.get("/me")
def get_me(
    session: Annotated[tuple[int, str], Depends(current_session)],
):
    user_id = session[0]
    user = execute_as(user_id, repository.get_user, user_id)
    is_admin = execute_as(user_id, repository.is_dorm_admin, user_id)
    return {"user": user, "is_admin": is_admin}


@router.post("/logout", status_code=204)
def logout(
    session: Annotated[tuple[int, str], Depends(current_session)],
):
    repository.revoke_api_session(session[1])


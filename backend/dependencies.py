import hashlib
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend import repository


bearer_scheme = HTTPBearer(auto_error=False)


def current_session(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> tuple[int, str]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Потрібно увійти в акаунт")

    token = credentials.credentials
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    user_id = repository.get_api_session_user(token_hash)
    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Сесія завершилася або відкликана. Увійдіть знову.",
        )
    return user_id, token_hash


def current_user_id(
    session: Annotated[tuple[int, str], Depends(current_session)],
) -> int:
    return session[0]


def execute_as(user_id: int, operation, *args, **kwargs):
    with repository.user_context(user_id):
        return operation(*args, **kwargs)

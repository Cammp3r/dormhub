from typing import Annotated

from fastapi import APIRouter, Depends

from backend import repository
from backend.dependencies import current_user_id, execute_as
from backend.schemas import ProfileUpdate


router = APIRouter(tags=["users"])


@router.get("/users/me")
def get_me(user_id: Annotated[int, Depends(current_user_id)]):
    return execute_as(user_id, repository.get_user, user_id)


@router.patch("/me/profile", status_code=204)
def update_profile(
    payload: ProfileUpdate,
    user_id: Annotated[int, Depends(current_user_id)],
):
    execute_as(
        user_id,
        repository.update_profile,
        user_id,
        payload.first_name,
        payload.last_name,
        payload.email,
    )

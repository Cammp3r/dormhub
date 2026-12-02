from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend import services
from backend.dependencies import current_user_id
from backend.schemas import ResidentResponse


router = APIRouter(prefix="/residents", tags=["residents"])


@router.get("/me", response_model=ResidentResponse)
def get_my_resident_record(
    user_id: Annotated[int, Depends(current_user_id)],
):
    return services.get_resident(user_id)


@router.get("", response_model=list[ResidentResponse])
def list_residents(
    user_id: Annotated[int, Depends(current_user_id)],
    search: Annotated[str | None, Query(max_length=150)] = None,
    room_id: Annotated[int | None, Query(gt=0)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return services.get_residents(user_id, search, room_id, limit, offset)

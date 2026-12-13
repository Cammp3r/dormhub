from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from backend import services
from backend.dependencies import current_user_id
from backend.schemas import (
    ResidencyCheckout,
    ResidencyCreate,
    ResidencyPlaceOption,
    ResidencyResponse,
)


router = APIRouter(prefix="/residencies", tags=["residencies"])


@router.get("/available-places", response_model=list[ResidencyPlaceOption])
def list_available_places(
    user_id: Annotated[int, Depends(current_user_id)],
):
    return services.get_available_residency_places(user_id)


@router.get("", response_model=list[ResidencyResponse])
def list_residencies(
    user_id: Annotated[int, Depends(current_user_id)],
    history: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return services.get_residencies(user_id, history, limit, offset)


@router.post("", status_code=status.HTTP_201_CREATED)
def assign_residency(
    payload: ResidencyCreate,
    user_id: Annotated[int, Depends(current_user_id)],
):
    residency_id = services.assign_residency(user_id, payload)
    return {"residency_id": residency_id}


@router.post("/{student_id}/checkout", status_code=status.HTTP_204_NO_CONTENT)
def checkout_resident(
    payload: ResidencyCheckout,
    student_id: Annotated[int, Path(gt=0)],
    user_id: Annotated[int, Depends(current_user_id)],
):
    services.checkout_resident(user_id, student_id, payload)

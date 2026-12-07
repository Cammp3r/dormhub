from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response, status

from backend import services
from backend.dependencies import current_user_id
from backend.schemas import RoomCreate, RoomResponse, RoomUpdate


router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.get("", response_model=list[RoomResponse])
def list_rooms(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_rooms(user_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreate,
    user_id: Annotated[int, Depends(current_user_id)],
):
    room_id = services.create_room(user_id, payload)
    return {"room_id": room_id}


@router.patch("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def update_room(
    payload: RoomUpdate,
    room_id: Annotated[int, Path(gt=0)],
    user_id: Annotated[int, Depends(current_user_id)],
):
    services.update_room(user_id, room_id, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(
    room_id: Annotated[int, Path(gt=0)],
    user_id: Annotated[int, Depends(current_user_id)],
):
    services.delete_room(user_id, room_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

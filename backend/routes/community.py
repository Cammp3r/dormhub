from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from backend import services
from backend.dependencies import current_user_id
from backend.schemas import MaintenanceRequestCreate


router = APIRouter(tags=["community"])


@router.get("/residents/me/room")
def my_room(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_my_room(user_id)


@router.get("/parking")
def parking_slots(
    user_id: Annotated[int, Depends(current_user_id)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return services.get_parking_slots(user_id, limit, offset)


@router.get("/requests/categories")
def request_categories(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_request_categories(user_id)


@router.get("/requests/statuses")
def request_statuses(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_request_statuses(user_id)


@router.get("/requests/repeated-report")
def repeated_request_report(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_repeated_request_report(user_id)


@router.get("/requests")
def requests(
    user_id: Annotated[int, Depends(current_user_id)],
    status: Annotated[str, Query(max_length=100)] = "Усі",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return services.get_requests(user_id, status, limit, offset)


@router.post("/requests", status_code=status.HTTP_201_CREATED)
def create_request(
    payload: MaintenanceRequestCreate,
    user_id: Annotated[int, Depends(current_user_id)],
):
    request_id = services.create_request(user_id, payload)
    return {"request_id": request_id}


@router.delete(
    "/requests/{request_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_request(
    request_id: int,
    user_id: Annotated[int, Depends(current_user_id)],
):
    services.delete_request(user_id, request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/admin/dorm")
def admin_dorm(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_admin_dorm(user_id)


@router.get("/rooms/occupancy-report")
def room_occupancy_report(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_room_occupancy_report(user_id)


@router.get("/vacancy-analytics")
def vacancy_application_report(
    user_id: Annotated[int, Depends(current_user_id)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return services.get_vacancy_application_report(user_id, limit, offset)

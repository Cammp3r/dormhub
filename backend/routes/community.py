from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend import services
from backend.dependencies import current_user_id


router = APIRouter(tags=["community"])


@router.get("/residents/me/room")
def my_room(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_my_room(user_id)


@router.get("/announcements")
def announcements(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_publications(user_id, "announcements")


@router.get("/parking")
def parking_slots(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_parking_slots(user_id)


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
):
    return services.get_requests(user_id, status)


@router.get("/admin/dorm")
def admin_dorm(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_admin_dorm(user_id)


@router.get("/rooms/occupancy-report")
def room_occupancy_report(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_room_occupancy_report(user_id)


@router.get("/vacancy-analytics")
def vacancy_application_report(
    user_id: Annotated[int, Depends(current_user_id)],
):
    return services.get_vacancy_application_report(user_id)

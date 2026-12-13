from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from backend import services
from backend.dependencies import current_user_id
from backend.schemas import VacancyCreate, VacancyResponse, VacancyUpdate


router = APIRouter(tags=["vacancies"])


@router.get("/vacancies", response_model=list[VacancyResponse])
def list_vacancies(
    user_id: Annotated[int, Depends(current_user_id)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return services.get_vacancies(user_id, limit, offset)


@router.post(
    "/vacancies/{vacancy_id}/applications",
    status_code=status.HTTP_201_CREATED,
)
def apply_for_vacancy(
    vacancy_id: Annotated[int, Path(gt=0)],
    user_id: Annotated[int, Depends(current_user_id)],
):
    application_id = services.apply_for_vacancy(user_id, vacancy_id)
    return {"application_id": application_id}


@router.post("/admin/vacancies", status_code=status.HTTP_201_CREATED)
def create_vacancy(
    payload: VacancyCreate,
    user_id: Annotated[int, Depends(current_user_id)],
):
    vacancy_id = services.create_vacancy(user_id, payload)
    return {"vacancy_id": vacancy_id}


@router.patch(
    "/admin/vacancies/{vacancy_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def update_vacancy(
    payload: VacancyUpdate,
    vacancy_id: Annotated[int, Path(gt=0)],
    user_id: Annotated[int, Depends(current_user_id)],
):
    services.update_vacancy(user_id, vacancy_id, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/admin/vacancies/{vacancy_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_vacancy(
    vacancy_id: Annotated[int, Path(gt=0)],
    user_id: Annotated[int, Depends(current_user_id)],
):
    services.delete_vacancy(user_id, vacancy_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

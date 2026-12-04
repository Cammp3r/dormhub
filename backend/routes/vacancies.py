from typing import Annotated

from fastapi import APIRouter, Depends, Path, status

from backend import services
from backend.dependencies import current_user_id
from backend.schemas import VacancyCreate, VacancyResponse


router = APIRouter(tags=["vacancies"])


@router.get("/vacancies", response_model=list[VacancyResponse])
def list_vacancies(user_id: Annotated[int, Depends(current_user_id)]):
    return services.get_vacancies(user_id)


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

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class ProfileUpdate(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    email: str = Field(min_length=1, max_length=150)


class ResidentResponse(BaseModel):
    student_id: int
    user_id: int
    first_name: str
    last_name: str
    email: str
    date_of_birth: date | None = None
    student_status: str
    enrollment_year: int | None
    room_id: int | None
    room_number: str | None
    place_id: int | None
    place_number: int | None
    total_count: int | None = None


class RoomCreate(BaseModel):
    room_number: str = Field(min_length=1, max_length=10)
    floor: int | None = None
    capacity: int = Field(ge=1, le=4)
    is_available: bool = True


class RoomUpdate(BaseModel):
    room_number: str = Field(min_length=1, max_length=10)
    floor: int | None = None
    capacity: int = Field(ge=1, le=4)
    is_available: bool


class PlaceResponse(BaseModel):
    place_id: int
    place_number: int
    is_available: bool
    occupied: bool


class RoomResponse(BaseModel):
    room_id: int
    dorm_id: int
    room_number: str
    floor: int | None
    capacity: int
    is_available: bool
    occupied: int
    places: list[PlaceResponse]


class ResidencyCreate(BaseModel):
    student_id: int = Field(gt=0)
    place_id: int = Field(gt=0)
    reason: str = Field(min_length=1, max_length=1000)


class ResidencyCheckout(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class ResidencyResponse(BaseModel):
    residency_id: int
    student_id: int
    resident_name: str
    dorm_id: int
    room_id: int
    room_number: str
    place_id: int
    place_number: int
    started_at: datetime
    ended_at: datetime | None
    start_reason: str
    end_reason: str | None
    total_count: int


class ResidencyPlaceOption(BaseModel):
    place_id: int
    room_id: int
    room_number: str
    place_number: int


class MaintenanceRequestCreate(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=5000)


class VacancyCreate(BaseModel):
    company_name: str = Field(min_length=1, max_length=100)
    job_name: str = Field(min_length=1, max_length=100)


class VacancyUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=100)
    job_name: str | None = Field(default=None, min_length=1, max_length=100)


class VacancyResponse(BaseModel):
    vacancy_id: int
    company_name: str
    job_name: str
    application_status: str | None
    can_apply: bool
    total_count: int | None = None

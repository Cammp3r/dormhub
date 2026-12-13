"""Business operations for authenticated API requests."""

from backend import repository


def _as_user(user_id, operation, *args, **kwargs):
    with repository.user_context(user_id):
        return operation(user_id, *args, **kwargs)


def _room_values(room_number, capacity):
    room_number = room_number.strip()
    if not room_number or len(room_number) > 10:
        raise ValueError("Номер кімнати має містити від 1 до 10 символів")
    if not isinstance(capacity, int) or isinstance(capacity, bool) or not 1 <= capacity <= 4:
        raise ValueError("Місткість кімнати має бути від 1 до 4")
    return room_number, capacity


def _residency_reason(value, operation):
    reason = value.strip()
    if not reason or len(reason) > 1000:
        raise ValueError(f"Причина {operation}: заповніть поле (до 1000 символів)")
    return reason


def get_resident(user_id):
    return _as_user(user_id, repository.get_resident)


def get_residents(user_id, search, room_id, limit, offset):
    return _as_user(user_id, repository.get_residents, search, room_id, limit, offset)


def get_my_room(user_id):
    return _as_user(user_id, repository.get_my_room)


def get_parking_slots(user_id, limit=50, offset=0):
    return _as_user(user_id, repository.get_parking_slots, limit, offset)


def get_request_categories(user_id):
    return _as_user(user_id, repository.get_request_categories)


def get_request_statuses(user_id):
    return _as_user(user_id, repository.get_request_statuses)


def get_requests(user_id, status, limit=50, offset=0):
    return _as_user(user_id, repository.get_requests, status, limit, offset)


def create_request(user_id, payload):
    category = payload.category.strip()
    description = payload.description.strip()
    if not category:
        raise ValueError("Оберіть категорію звернення")
    if not description:
        raise ValueError("Опишіть проблему")
    return _as_user(
        user_id,
        repository.create_request,
        category,
        description,
    )


def delete_request(user_id, request_id):
    return _as_user(user_id, repository.delete_request, request_id)


def get_repeated_request_report(user_id):
    return _as_user(user_id, repository.get_repeated_request_report)


def get_admin_dorm(user_id):
    return _as_user(user_id, repository.get_admin_dorm)


def get_room_occupancy_report(user_id):
    return _as_user(user_id, repository.get_room_occupancy_report)


def get_vacancy_application_report(user_id, limit=50, offset=0):
    return _as_user(user_id, repository.get_vacancy_application_report, limit, offset)


def get_vacancies(user_id, limit=50, offset=0):
    return _as_user(user_id, repository.get_vacancies, limit, offset)


def apply_for_vacancy(user_id, vacancy_id):
    return _as_user(user_id, repository.apply_for_vacancy, vacancy_id)


def create_vacancy(user_id, payload):
    company_name = payload.company_name.strip()
    job_name = payload.job_name.strip()
    if not company_name or not job_name:
        raise ValueError("Заповніть назву компанії та вакансії")
    return _as_user(
        user_id,
        repository.create_vacancy,
        company_name,
        job_name,
    )


def update_vacancy(user_id, vacancy_id, payload):
    company_name = (
        payload.company_name.strip()
        if payload.company_name is not None
        else None
    )
    job_name = payload.job_name.strip() if payload.job_name is not None else None
    if company_name is not None and not company_name:
        raise ValueError("Назва компанії не може бути порожньою")
    if job_name is not None and not job_name:
        raise ValueError("Назва вакансії не може бути порожньою")
    if company_name is None and job_name is None:
        raise ValueError("Укажіть щонайменше одне поле для оновлення")
    return _as_user(
        user_id,
        repository.update_vacancy,
        vacancy_id,
        company_name,
        job_name,
    )


def delete_vacancy(user_id, vacancy_id):
    return _as_user(user_id, repository.delete_vacancy, vacancy_id)


def get_rooms(user_id, limit=50, offset=0):
    return _as_user(user_id, repository.get_rooms, limit, offset)


def create_room(user_id, payload):
    room_number, capacity = _room_values(payload.room_number, payload.capacity)
    return _as_user(
        user_id,
        repository.create_room,
        room_number,
        payload.floor,
        capacity,
        payload.is_available,
    )


def update_room(user_id, room_id, payload):
    room_number, capacity = _room_values(payload.room_number, payload.capacity)
    return _as_user(
        user_id,
        repository.update_room,
        room_id,
        room_number,
        payload.floor,
        capacity,
        payload.is_available,
    )


def delete_room(user_id, room_id):
    return _as_user(user_id, repository.delete_room, room_id)


def get_residencies(user_id, history, limit=50, offset=0):
    return _as_user(user_id, repository.get_residencies, history, limit, offset)


def get_available_residency_places(user_id):
    candidates = _as_user(user_id, repository.get_residency_place_candidates)
    return [
        {
            "place_id": candidate["place_id"],
            "room_id": candidate["room_id"],
            "room_number": candidate["room_number"],
            "place_number": candidate["place_number"],
        }
        for candidate in candidates
        if candidate["room_available"]
        and candidate["place_available"]
        and not candidate["occupied"]
        and candidate["place_number"] <= candidate["capacity"]
    ]


def assign_residency(user_id, payload):
    reason = _residency_reason(payload.reason, "поселення")
    return _as_user(
        user_id,
        repository.assign_residency,
        payload.student_id,
        payload.place_id,
        reason,
    )


def checkout_resident(user_id, student_id, payload):
    reason = _residency_reason(payload.reason, "виселення")
    return _as_user(
        user_id,
        repository.checkout_resident,
        student_id,
        reason,
    )

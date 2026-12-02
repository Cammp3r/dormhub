"""Business operations for authenticated API requests."""

from backend import repository


def _as_user(user_id, operation, *args, **kwargs):
    with repository.user_context(user_id):
        return operation(user_id, *args, **kwargs)


def get_resident(user_id):
    return _as_user(user_id, repository.get_resident)


def get_residents(user_id, search, room_id, limit, offset):
    return _as_user(user_id, repository.get_residents, search, room_id, limit, offset)


def get_rooms(user_id):
    return _as_user(user_id, repository.get_rooms)


def create_room(user_id, payload):
    return _as_user(
        user_id,
        repository.create_room,
        payload.room_number,
        payload.floor,
        payload.capacity,
        payload.is_available,
    )


def update_room(user_id, room_id, payload):
    return _as_user(
        user_id,
        repository.update_room,
        room_id,
        payload.room_number,
        payload.floor,
        payload.capacity,
        payload.is_available,
    )


def get_residencies(user_id, history):
    return _as_user(user_id, repository.get_residencies, history)


def assign_residency(user_id, payload):
    return _as_user(
        user_id,
        repository.assign_residency,
        payload.student_id,
        payload.place_id,
        payload.reason,
    )


def checkout_resident(user_id, student_id, payload):
    return _as_user(
        user_id,
        repository.checkout_resident,
        student_id,
        payload.reason,
    )

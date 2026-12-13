import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


_access_token = None
_current_user = None


def _request(method, path, body=None, authenticated=True):
    base_url = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if authenticated:
        if not _access_token:
            raise PermissionError("Увійдіть до акаунта")
        headers["Authorization"] = f"Bearer {_access_token}"

    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    request = Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=10) as response:
            if response.status == 204:
                return None
            response_body = response.read()
            return json.loads(response_body.decode("utf-8")) if response_body else None
    except HTTPError as error:
        try:
            payload = json.loads(error.read().decode("utf-8"))
            detail = payload.get("detail", "API request failed")
        except (UnicodeDecodeError, json.JSONDecodeError):
            detail = "API request failed"
        if error.code == 401:
            _clear_session()
            raise PermissionError(detail) from error
        if error.code == 403:
            raise PermissionError(detail) from error
        if error.code in (409, 422):
            raise ValueError(detail) from error
        raise RuntimeError(f"Помилка API ({error.code}): {detail}") from error
    except URLError as error:
        raise RuntimeError(
            "Не вдалося підключитися до backend API. Перевірте, чи запущений сервіс API."
        ) from error
    except TimeoutError as error:
        raise RuntimeError("Backend API не відповів вчасно.") from error


def login(first_name, last_name):
    global _access_token, _current_user
    _clear_session()
    response = _request(
        "POST",
        "/auth/login",
        {"first_name": first_name, "last_name": last_name},
        authenticated=False,
    )
    _access_token = response["access_token"]
    _current_user = response["user"]
    return _current_user


def logout():
    try:
        if _access_token:
            _request("POST", "/auth/logout")
    finally:
        _clear_session()


def _clear_session():
    global _access_token, _current_user
    _access_token = None
    _current_user = None


def get_user_name(user):
    return f"{user['first_name']} {user['last_name']}"


def get_user(user_id):
    global _current_user
    response = _request("GET", "/users/me")
    if response["user_id"] != user_id:
        raise PermissionError("Не можна переглядати профіль іншого користувача")
    _current_user = response
    return response


def is_dorm_admin(user_id):
    response = _request("GET", "/auth/me")
    if response["user"]["user_id"] != user_id:
        raise PermissionError("Не можна перевіряти права іншого користувача")
    return response["is_admin"]


def update_profile(user_id, first_name, last_name, email):
    if _current_user is None or _current_user["user_id"] != user_id:
        raise PermissionError("Можна редагувати лише власний профіль")
    _request(
        "PATCH",
        "/me/profile",
        {"first_name": first_name, "last_name": last_name, "email": email},
    )
    _current_user.update(
        first_name=first_name,
        last_name=last_name,
        email=email,
    )


def get_available_residency_places():
    return _request("GET", "/residencies/available-places")


def get_rooms(limit=50, offset=0):
    query = urlencode({"limit": limit, "offset": offset})
    return _request("GET", f"/rooms?{query}")


def save_room(
    room_id=None,
    room_number=None,
    floor=None,
    capacity=None,
    is_available=True,
):
    payload = {
        "room_number": room_number,
        "floor": floor,
        "capacity": capacity,
        "is_available": is_available,
    }
    if room_id is None:
        return _request("POST", "/rooms", payload)
    return _request("PATCH", f"/rooms/{room_id}", payload)


def delete_room(room_id):
    return _request("DELETE", f"/rooms/{room_id}")


def get_residents(search=None, room_id=None, limit=50, offset=0):
    query = {
        "limit": limit,
        "offset": offset,
    }
    if search:
        query["search"] = search
    if room_id is not None:
        query["room_id"] = room_id
    return _request("GET", f"/residents?{urlencode(query)}")


def get_residencies(history=False, limit=50, offset=0):
    query = urlencode({"history": str(history).lower(), "limit": limit, "offset": offset})
    return _request("GET", f"/residencies?{query}")


def get_my_room(user_id):
    if _current_user is None or _current_user["user_id"] != user_id:
        raise PermissionError("Не можна переглядати дані іншого користувача")
    return _request("GET", "/residents/me/room")


def get_parking_slots(limit=50, offset=0):
    query = urlencode({"limit": limit, "offset": offset})
    return _request("GET", f"/parking?{query}")


def get_all_parking_slots():
    slots = []
    offset = 0
    while True:
        page = get_parking_slots(limit=100, offset=offset)
        slots.extend(page)
        if len(page) < 100:
            return slots
        offset += len(page)


def get_request_categories():
    return _request("GET", "/requests/categories")


def get_request_statuses():
    return _request("GET", "/requests/statuses")


def get_requests(admin=False, status="Усі", limit=50, offset=0):
    query = urlencode({"status": status, "limit": limit, "offset": offset})
    return _request("GET", f"/requests?{query}")


def create_request(category, description):
    return _request(
        "POST",
        "/requests",
        {"category": category, "description": description},
    )


def delete_request(request_id):
    return _request("DELETE", f"/requests/{request_id}")


def get_repeated_request_report():
    return _request("GET", "/requests/repeated-report")


def get_admin_dorm():
    return _request("GET", "/admin/dorm")


def get_admin_rooms():
    rooms = []
    offset = 0
    while True:
        page = get_rooms(limit=100, offset=offset)
        rooms.extend(page)
        if len(page) < 100:
            return rooms
        offset += len(page)


def get_admin_residents(search="", room_id=None, limit=50, offset=0):
    return get_residents(search, room_id, limit, offset)


def get_room_occupancy_report():
    return _request("GET", "/rooms/occupancy-report")


def get_vacancy_application_report(limit=50, offset=0):
    query = urlencode({"limit": limit, "offset": offset})
    return _request("GET", f"/vacancy-analytics?{query}")


def get_vacancies(limit=50, offset=0):
    query = urlencode({"limit": limit, "offset": offset})
    return _request("GET", f"/vacancies?{query}")


def apply_for_vacancy(vacancy_id):
    return _request("POST", f"/vacancies/{vacancy_id}/applications")


def create_vacancy(company_name, job_name):
    return _request(
        "POST",
        "/admin/vacancies",
        {"company_name": company_name, "job_name": job_name},
    )


def update_vacancy(vacancy_id, company_name=None, job_name=None):
    payload = {}
    if company_name is not None:
        payload["company_name"] = company_name
    if job_name is not None:
        payload["job_name"] = job_name
    return _request("PATCH", f"/admin/vacancies/{vacancy_id}", payload)


def delete_vacancy(vacancy_id):
    return _request("DELETE", f"/admin/vacancies/{vacancy_id}")


def assign_residency(student_id, place_id, reason):
    return _request(
        "POST",
        "/residencies",
        {"student_id": student_id, "place_id": place_id, "reason": reason},
    )


def checkout_resident(student_id, reason):
    return _request(
        "POST",
        f"/residencies/{student_id}/checkout",
        {"reason": reason},
    )

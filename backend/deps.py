"""Поточний користувач запиту та перевірки прав.

Права визначаються лише на сервері: за токеном сесії завантажуються ролі
персоналу та поточне проживання. Клієнтські user_id чи ролі не приймаються.
"""
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend import database as db
from backend.security import token_hash

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class Residency:
    student_id: int
    residency_id: int | None
    property_id: int
    property_name: str
    room_id: int
    room_number: str
    floor: int | None
    place_id: int
    place_number: int


@dataclass
class CurrentUser:
    user_id: int
    email: str
    first_name: str
    last_name: str
    token_hash: str
    is_superadmin: bool = False
    manage_property_ids: set[int] = field(default_factory=set)
    tech_property_ids: set[int] = field(default_factory=set)
    residency: Residency | None = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def is_staff(self) -> bool:
        return bool(self.manage_property_ids or self.tech_property_ids)

    def can_manage(self, property_id: int) -> bool:
        return property_id in self.manage_property_ids

    def can_work(self, property_id: int) -> bool:
        """Персонал або технік цієї резиденції."""
        return property_id in self.manage_property_ids or property_id in self.tech_property_ids


def forbidden(message: str = "Недостатньо прав для цієї дії") -> HTTPException:
    return HTTPException(status_code=403, detail=message)


def not_found(message: str = "Не знайдено") -> HTTPException:
    return HTTPException(status_code=404, detail=message)


def conflict(message: str) -> HTTPException:
    return HTTPException(status_code=409, detail=message)


def bad_request(message: str) -> HTTPException:
    return HTTPException(status_code=422, detail=message)


def load_user(user_id: int, session_hash: str = "") -> CurrentUser | None:
    row = db.fetch_one(
        "SELECT user_id, email, first_name, last_name FROM users "
        "WHERE user_id = %s AND status = 'active'",
        (user_id,),
    )
    if row is None:
        return None
    user = CurrentUser(token_hash=session_hash, **row)

    roles = db.fetch_all(
        """
        SELECT ra.role, p.property_id
        FROM role_assignments ra
        JOIN properties p ON
             (ra.role IN ('staff', 'technician') AND p.property_id = ra.property_id)
          OR (ra.role = 'org_admin' AND p.organization_id = ra.organization_id)
          OR ra.role = 'superadmin'
        WHERE ra.user_id = %s
        """,
        (user_id,),
    )
    user.is_superadmin = bool(
        db.fetch_val(
            "SELECT 1 FROM role_assignments WHERE user_id = %s AND role = 'superadmin'",
            (user_id,),
        )
    )
    for role in roles:
        if role["role"] == "technician":
            user.tech_property_ids.add(role["property_id"])
        else:
            user.manage_property_ids.add(role["property_id"])

    residency = db.fetch_one(
        """
        SELECT s.student_id, h.residency_id, r.property_id, p.name AS property_name,
               r.room_id, r.room_number, r.floor, rp.place_id, rp.place_number
        FROM students s
        JOIN room_places rp ON rp.place_id = s.place_id
        JOIN rooms r ON r.room_id = rp.room_id
        JOIN properties p ON p.property_id = r.property_id
        LEFT JOIN residencies h ON h.student_id = s.student_id AND h.ended_at IS NULL
        WHERE s.user_id = %s
        """,
        (user_id,),
    )
    if residency is not None:
        user.residency = Residency(**residency)
    return user


def current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Потрібно увійти в акаунт")
    hashed = token_hash(credentials.credentials)
    with db.transaction():
        session = db.fetch_one(
            """
            UPDATE api_sessions SET last_seen_at = now()
            WHERE token_hash = %s AND revoked_at IS NULL AND expires_at > now()
            RETURNING user_id
            """,
            (hashed,),
        )
        if session is None:
            raise HTTPException(status_code=401, detail="Сесія завершилася. Увійдіть знову.")
        user = load_user(session["user_id"], hashed)
    if user is None:
        raise HTTPException(status_code=401, detail="Акаунт заблоковано або видалено")
    return user


CurrentUserDep = Annotated[CurrentUser, Depends(current_user)]


def require_resident(user: CurrentUser) -> Residency:
    if user.residency is None:
        raise forbidden("Ця функція доступна мешканцям гуртожитку")
    return user.residency


def require_manage(user: CurrentUser, property_id: int) -> None:
    if not user.can_manage(property_id):
        raise forbidden("Ця дія доступна адміністрації резиденції")


def require_work(user: CurrentUser, property_id: int) -> None:
    if not user.can_work(property_id):
        raise forbidden("Ця дія доступна персоналу резиденції")


def member_property_id(user: CurrentUser, property_id: int | None = None) -> int:
    """Резиденція, у межах якої користувач бачить спільноту.

    Мешканець працює зі своєю резиденцією; персонал передає property_id
    однієї з резиденцій, якими керує.
    """
    if property_id is not None:
        if user.can_work(property_id):
            return property_id
        if user.residency and user.residency.property_id == property_id:
            return property_id
        raise forbidden("Немає доступу до цієї резиденції")
    if user.residency is not None:
        return user.residency.property_id
    staff_ids = sorted(user.manage_property_ids | user.tech_property_ids)
    if len(staff_ids) == 1:
        return staff_ids[0]
    if staff_ids:
        raise bad_request("Оберіть резиденцію")
    raise forbidden("Ця функція доступна мешканцям гуртожитку")

"""Адміністрування платформи: організації, резиденції, персонал.

Суперадмін керує всім; адміністратор організації - її резиденціями й персоналом.
"""
import secrets

from fastapi import APIRouter
from pydantic import BaseModel, EmailStr, Field

from backend import database as db
from backend.common import audit, notify
from backend.deps import CurrentUser, CurrentUserDep, conflict, forbidden, not_found

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _org_ids(user: CurrentUser) -> list[int] | None:
    """None означає «усі організації» (суперадмін)."""
    if user.is_superadmin:
        return None
    ids = [row["organization_id"] for row in db.fetch_all(
        "SELECT organization_id FROM role_assignments WHERE user_id = %s AND role = 'org_admin'",
        (user.user_id,))]
    if not ids:
        raise forbidden("Розділ доступний адміністраторам організацій")
    return ids


def _require_org(user: CurrentUser, organization_id: int) -> None:
    ids = _org_ids(user)
    if ids is not None and organization_id not in ids:
        raise forbidden("Немає доступу до цієї організації")


@router.get("/organizations")
def organizations(user: CurrentUserDep):
    ids = _org_ids(user)
    return db.fetch_all(
        """
        SELECT o.*, (SELECT count(*) FROM properties p WHERE p.organization_id = o.organization_id)::int
                    AS properties
        FROM organizations o
        WHERE %s::int[] IS NULL OR o.organization_id = ANY(%s::int[])
        ORDER BY o.name
        """,
        (ids, ids),
    )


class OrganizationIn(BaseModel):
    kind: str = Field(pattern="^(university|college|private)$")
    name: str = Field(min_length=2, max_length=200)
    short_name: str | None = Field(default=None, max_length=30)
    city: str = Field(default="", max_length=60)


@router.post("/organizations", status_code=201)
def create_organization(payload: OrganizationIn, user: CurrentUserDep):
    if not user.is_superadmin:
        raise forbidden("Створювати організації може лише оператор платформи")
    return {
        "organization_id": db.fetch_val(
            "INSERT INTO organizations (kind, name, short_name, city) VALUES (%s, %s, %s, %s) "
            "RETURNING organization_id",
            (payload.kind, payload.name.strip(), payload.short_name, payload.city.strip()),
        )
    }


@router.get("/properties")
def properties(user: CurrentUserDep):
    ids = _org_ids(user)
    return db.fetch_all(
        """
        SELECT p.property_id, p.name, p.city, p.address, p.is_published, p.join_code,
               o.organization_id, o.name AS organization_name,
               (SELECT count(*) FROM rooms r WHERE r.property_id = p.property_id)::int AS rooms,
               (SELECT count(*) FROM students s JOIN rooms r ON r.room_id = s.room_id
                WHERE r.property_id = p.property_id AND s.place_id IS NOT NULL)::int AS residents
        FROM properties p JOIN organizations o ON o.organization_id = p.organization_id
        WHERE %s::int[] IS NULL OR p.organization_id = ANY(%s::int[])
        ORDER BY o.name, p.name
        """,
        (ids, ids),
    )


class PropertyCreateIn(BaseModel):
    organization_id: int
    name: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=60)
    address: str = Field(min_length=3, max_length=150)


@router.post("/properties", status_code=201)
def create_property(payload: PropertyCreateIn, user: CurrentUserDep):
    _require_org(user, payload.organization_id)
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    with db.transaction():
        if db.fetch_val("SELECT 1 FROM properties WHERE address = %s", (payload.address.strip(),)):
            raise conflict("Резиденція з такою адресою вже існує")
        property_id = db.fetch_val(
            """
            INSERT INTO properties (organization_id, name, city, address, join_code)
            VALUES (%s, %s, %s, %s, %s) RETURNING property_id
            """,
            (payload.organization_id, payload.name.strip(), payload.city.strip(),
             payload.address.strip(), "".join(secrets.choice(alphabet) for _ in range(8))),
        )
        db.execute("INSERT INTO building_status (property_id) VALUES (%s)", (property_id,))
        audit(user.user_id, property_id, "create", "property", property_id)
        return {"property_id": property_id}


def _property_org(property_id: int) -> int:
    org = db.fetch_val("SELECT organization_id FROM properties WHERE property_id = %s", (property_id,))
    if org is None:
        raise not_found("Резиденцію не знайдено")
    return org


@router.get("/properties/{property_id}/staff")
def property_staff(property_id: int, user: CurrentUserDep):
    if not user.can_manage(property_id):
        _require_org(user, _property_org(property_id))
    return db.fetch_all(
        """
        SELECT ra.assignment_id, ra.role, u.user_id, u.first_name, u.last_name, u.email
        FROM role_assignments ra JOIN users u ON u.user_id = ra.user_id
        WHERE ra.property_id = %s ORDER BY ra.role, u.last_name
        """,
        (property_id,),
    )


class StaffIn(BaseModel):
    email: EmailStr
    role: str = Field(pattern="^(staff|technician)$")


@router.post("/properties/{property_id}/staff", status_code=201)
def add_staff(property_id: int, payload: StaffIn, user: CurrentUserDep):
    # Комендант може сам додавати техніків; комендантів призначає адміністратор організації.
    if payload.role != "technician" or not user.can_manage(property_id):
        _require_org(user, _property_org(property_id))
    with db.transaction():
        target = db.fetch_val("SELECT user_id FROM users WHERE lower(email) = %s", (payload.email.lower(),))
        if target is None:
            raise not_found("Користувача з таким email не знайдено. Попросіть його зареєструватися.")
        inserted = db.execute(
            "INSERT INTO role_assignments (user_id, role, property_id) VALUES (%s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (target, payload.role, property_id),
        )
        if not inserted:
            raise conflict("Ця роль уже призначена")
        notify(target, "role", "Вам надано доступ персоналу",
               "Розділ «Керування» тепер доступний у меню.", "/staff")
        audit(user.user_id, property_id, "grant", "role", target, role=payload.role)


@router.delete("/properties/{property_id}/staff/{assignment_id}", status_code=204)
def remove_staff(property_id: int, assignment_id: int, user: CurrentUserDep):
    role = db.fetch_val("SELECT role FROM role_assignments WHERE assignment_id = %s AND property_id = %s",
                        (assignment_id, property_id))
    if role is None:
        raise not_found("Призначення не знайдено")
    if role != "technician" or not user.can_manage(property_id):
        _require_org(user, _property_org(property_id))
    db.execute("DELETE FROM role_assignments WHERE assignment_id = %s", (assignment_id,))
    audit(user.user_id, property_id, "revoke", "role", assignment_id)


@router.get("/properties/{property_id}/audit")
def audit_log(property_id: int, user: CurrentUserDep, limit: int = 100):
    if not user.can_manage(property_id):
        _require_org(user, _property_org(property_id))
    return db.fetch_all(
        """
        SELECT a.audit_id, a.action, a.entity_type, a.entity_id, a.details, a.created_at,
               u.first_name || ' ' || u.last_name AS actor_name
        FROM audit_log a LEFT JOIN users u ON u.user_id = a.actor_id
        WHERE a.property_id = %s ORDER BY a.created_at DESC LIMIT %s
        """,
        (property_id, max(1, min(limit, 500))),
    )

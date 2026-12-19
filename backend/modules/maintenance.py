"""Ремонтні звернення: мешканець створює з фото, персонал призначає техніка,
технік виконує, мешканець оцінює. Кожна зміна стану пишеться в історію.
"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import audit, notify, property_staff_ids
from backend.deps import (
    CurrentUserDep,
    conflict,
    forbidden,
    not_found,
    require_resident,
    require_work,
)
from backend.modules.media import attach, media_for

router = APIRouter(prefix="/api", tags=["maintenance"])

STATE_LABELS = {
    "new": "Нове",
    "assigned": "Призначено",
    "in_progress": "У роботі",
    "resolved": "Виконано",
    "closed": "Закрито",
    "cancelled": "Скасовано",
}
OPEN_STATES = ("new", "assigned", "in_progress")

REQUEST_SELECT = """
    SELECT mr.request_id, mr.property_id, mr.category, mr.description, mr.state, mr.priority,
           mr.location, mr.location_note, mr.permission_to_enter, mr.response,
           mr.created_at, mr.updated_at, mr.resolved_at, mr.rating, mr.rating_comment,
           mr.author_id, a.first_name || ' ' || a.last_name AS author_name, a.phone AS author_phone,
           r.room_number, r.floor,
           mr.assigned_to, t.first_name || ' ' || t.last_name AS assignee_name
    FROM maintenance_requests mr
    JOIN users a ON a.user_id = mr.author_id
    LEFT JOIN rooms r ON r.room_id = mr.room_id
    LEFT JOIN users t ON t.user_id = mr.assigned_to
"""


def _with_details(rows: list[dict]) -> list[dict]:
    ids = [row["request_id"] for row in rows]
    photos = media_for("maintenance", ids)
    history = db.fetch_all(
        """
        SELECT h.request_id, h.state, h.response AS comment, h.changed_at,
               u.first_name || ' ' || u.last_name AS changed_by_name
        FROM request_status_history h JOIN users u ON u.user_id = h.changed_by
        WHERE h.request_id = ANY(%s) ORDER BY h.changed_at
        """,
        (ids,),
    ) if ids else []
    by_request: dict[int, list] = {}
    for item in history:
        by_request.setdefault(item.pop("request_id"), []).append(item)
    for row in rows:
        row["photos"] = photos.get(row["request_id"], [])
        row["history"] = by_request.get(row["request_id"], [])
    return rows


@router.get("/maintenance/categories")
def categories(user: CurrentUserDep):
    return [row["name"] for row in db.fetch_all("SELECT name FROM request_categories ORDER BY sort_order, name")]


class RequestIn(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=5, max_length=3000)
    priority: str = Field(default="normal", pattern="^(low|normal|high|emergency)$")
    location: str = Field(default="room", pattern="^(room|common)$")
    location_note: str = Field(default="", max_length=200)
    permission_to_enter: bool = False
    media_ids: list[int] = Field(default_factory=list, max_length=6)


@router.get("/maintenance")
def my_requests(user: CurrentUserDep):
    rows = db.fetch_all(REQUEST_SELECT + " WHERE mr.author_id = %s ORDER BY mr.created_at DESC",
                        (user.user_id,))
    return _with_details(rows)


@router.post("/maintenance", status_code=201)
def create_request(payload: RequestIn, user: CurrentUserDep):
    residency = require_resident(user)
    with db.transaction():
        if not db.fetch_val("SELECT 1 FROM request_categories WHERE name = %s", (payload.category,)):
            raise ValueError("Оберіть категорію зі списку")
        if payload.location == "common" and not payload.location_note.strip():
            raise ValueError("Вкажіть, де саме проблема (наприклад, «кухня 3 поверху»)")
        request_id = db.fetch_val(
            """
            INSERT INTO maintenance_requests
                (property_id, room_id, author_id, category, description, priority, location,
                 location_note, permission_to_enter)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING request_id
            """,
            (residency.property_id, residency.room_id if payload.location == "room" else None,
             user.user_id, payload.category, payload.description.strip(), payload.priority,
             payload.location, payload.location_note.strip(), payload.permission_to_enter),
        )
        db.execute(
            "INSERT INTO request_status_history (request_id, changed_by, state, response) "
            "VALUES (%s, %s, 'new', '')",
            (request_id, user.user_id),
        )
        attach(payload.media_ids, "maintenance", request_id, user.user_id)
        title = "Аварійне звернення!" if payload.priority == "emergency" else "Нове ремонтне звернення"
        notify(property_staff_ids(residency.property_id), "maintenance", title,
               f"{payload.category}: {payload.description[:120]}", "/staff/maintenance")
        return {"request_id": request_id}


def _own_request(request_id: int, user_id: int) -> dict:
    row = db.fetch_one(
        "SELECT * FROM maintenance_requests WHERE request_id = %s FOR UPDATE", (request_id,)
    )
    if row is None or row["author_id"] != user_id:
        raise not_found("Звернення не знайдено")
    return row


@router.post("/maintenance/{request_id}/cancel", status_code=204)
def cancel_request(request_id: int, user: CurrentUserDep):
    with db.transaction():
        row = _own_request(request_id, user.user_id)
        if row["state"] not in ("new", "assigned"):
            raise conflict("Звернення вже в роботі, його не можна скасувати")
        db.execute(
            "UPDATE maintenance_requests SET state = 'cancelled', updated_at = now() WHERE request_id = %s",
            (request_id,),
        )
        db.execute(
            "INSERT INTO request_status_history (request_id, changed_by, state, response) "
            "VALUES (%s, %s, 'cancelled', 'Скасовано автором')",
            (request_id, user.user_id),
        )


class RateIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)
    reopen: bool = False


@router.post("/maintenance/{request_id}/rate", status_code=204)
def rate_request(request_id: int, payload: RateIn, user: CurrentUserDep):
    with db.transaction():
        row = _own_request(request_id, user.user_id)
        if row["state"] != "resolved":
            raise conflict("Оцінити можна виконане звернення")
        new_state = "in_progress" if payload.reopen else "closed"
        db.execute(
            """
            UPDATE maintenance_requests SET state = %s, rating = %s, rating_comment = %s,
                   updated_at = now()
            WHERE request_id = %s
            """,
            (new_state, None if payload.reopen else payload.rating, payload.comment.strip(), request_id),
        )
        comment = ("Повторно відкрито: " if payload.reopen else f"Оцінка {payload.rating}/5. ") + payload.comment.strip()
        db.execute(
            "INSERT INTO request_status_history (request_id, changed_by, state, response) "
            "VALUES (%s, %s, %s, %s)",
            (request_id, user.user_id, new_state, comment.strip()),
        )
        if payload.reopen:
            notify(property_staff_ids(row["property_id"]) + ([row["assigned_to"]] if row["assigned_to"] else []),
                   "maintenance", "Звернення відкрито повторно", payload.comment[:160], "/staff/maintenance")


# --- Персонал і техніки ------------------------------------------------------

@router.get("/staff/{property_id}/maintenance")
def staff_requests(property_id: int, user: CurrentUserDep, state: str | None = None,
                   mine: bool = False, limit: int = 100, offset: int = 0):
    require_work(user, property_id)
    only_mine = mine or not user.can_manage(property_id)
    rows = db.fetch_all(
        REQUEST_SELECT + """
        WHERE mr.property_id = %(pid)s
          AND (%(state)s::text IS NULL OR mr.state = %(state)s)
          AND (NOT %(mine)s OR mr.assigned_to = %(uid)s)
        ORDER BY CASE mr.priority WHEN 'emergency' THEN 0 WHEN 'high' THEN 1
                 WHEN 'normal' THEN 2 ELSE 3 END, mr.created_at DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        {"pid": property_id, "state": state, "mine": only_mine, "uid": user.user_id,
         "limit": max(1, min(limit, 300)), "offset": max(0, offset)},
    )
    return _with_details(rows)


@router.get("/staff/{property_id}/technicians")
def technicians(property_id: int, user: CurrentUserDep):
    require_work(user, property_id)
    return db.fetch_all(
        """
        SELECT DISTINCT u.user_id, u.first_name || ' ' || u.last_name AS name, ra.role,
               (SELECT count(*) FROM maintenance_requests mr WHERE mr.assigned_to = u.user_id
                AND mr.state IN ('assigned', 'in_progress'))::int AS open_requests
        FROM role_assignments ra JOIN users u ON u.user_id = ra.user_id
        WHERE ra.property_id = %s AND ra.role IN ('technician', 'staff')
        ORDER BY ra.role DESC, name
        """,
        (property_id,),
    )


class UpdateIn(BaseModel):
    state: str | None = Field(default=None, pattern="^(new|assigned|in_progress|resolved|closed|cancelled)$")
    assigned_to: int | None = None
    comment: str = Field(default="", max_length=2000)


ALLOWED = {
    "new": {"assigned", "in_progress", "cancelled"},
    "assigned": {"in_progress", "resolved", "cancelled", "new"},
    "in_progress": {"resolved", "assigned"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
    "cancelled": set(),
}


@router.post("/staff/{property_id}/maintenance/{request_id}/update", status_code=204)
def update_request(property_id: int, request_id: int, payload: UpdateIn, user: CurrentUserDep):
    require_work(user, property_id)
    is_manager = user.can_manage(property_id)
    with db.transaction():
        row = db.fetch_one(
            "SELECT * FROM maintenance_requests WHERE request_id = %s AND property_id = %s FOR UPDATE",
            (request_id, property_id),
        )
        if row is None:
            raise not_found("Звернення не знайдено")
        if not is_manager and row["assigned_to"] != user.user_id:
            raise forbidden("Технік може змінювати лише призначені йому звернення")

        new_state = payload.state or row["state"]
        assignee = row["assigned_to"]
        if payload.assigned_to is not None and payload.assigned_to != row["assigned_to"]:
            if not is_manager:
                raise forbidden("Призначати виконавця може лише адміністрація")
            if not db.fetch_val(
                "SELECT 1 FROM role_assignments WHERE user_id = %s AND property_id = %s "
                "AND role IN ('technician', 'staff')",
                (payload.assigned_to, property_id),
            ):
                raise ValueError("Виконавець не працює в цій резиденції")
            assignee = payload.assigned_to
            if payload.state is None and row["state"] == "new":
                new_state = "assigned"
        if new_state != row["state"] and new_state not in ALLOWED[row["state"]]:
            raise conflict(f"Не можна змінити стан «{STATE_LABELS[row['state']]}» на «{STATE_LABELS[new_state]}»")
        if not is_manager and new_state not in ("in_progress", "resolved", row["state"]):
            raise forbidden("Технік може лише взяти звернення в роботу або позначити виконаним")
        if new_state == row["state"] and assignee == row["assigned_to"] and not payload.comment.strip():
            raise ValueError("Немає змін")

        db.execute(
            """
            UPDATE maintenance_requests
            SET state = %s, assigned_to = %s, response = CASE WHEN %s <> '' THEN %s ELSE response END,
                resolved_at = CASE WHEN %s = 'resolved' THEN now() ELSE resolved_at END,
                updated_at = now()
            WHERE request_id = %s
            """,
            (new_state, assignee, payload.comment.strip(), payload.comment.strip(), new_state, request_id),
        )
        db.execute(
            "INSERT INTO request_status_history (request_id, changed_by, state, response) "
            "VALUES (%s, %s, %s, %s)",
            (request_id, user.user_id, new_state, payload.comment.strip()),
        )
        if new_state != row["state"] or payload.comment.strip():
            body = STATE_LABELS[new_state] + (f": {payload.comment.strip()}" if payload.comment.strip() else "")
            notify(row["author_id"], "maintenance", f"Звернення «{row['category']}»", body, "/maintenance")
        if assignee and assignee != row["assigned_to"]:
            notify(assignee, "maintenance", "Вам призначено звернення",
                   f"{row['category']}: {row['description'][:120]}", "/staff/maintenance")
        audit(user.user_id, property_id, "update", "maintenance", request_id,
              state=new_state, assigned_to=assignee)

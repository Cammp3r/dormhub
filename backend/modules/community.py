"""Офіційні оголошення, події з реєстрацією та барахолка резиденції."""
from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import audit, media_url, notify, property_resident_ids
from backend.deps import (
    CurrentUserDep,
    conflict,
    forbidden,
    member_property_id,
    not_found,
    require_manage,
    require_resident,
)
from backend.modules.media import attach, media_for

router = APIRouter(prefix="/api", tags=["community"])


# --- Оголошення --------------------------------------------------------------

def _audience_floor(user, property_id: int) -> int | None:
    """Поверх мешканця (для фільтра оголошень поверху); персонал бачить усе."""
    if user.can_work(property_id):
        return None
    return user.residency.floor if user.residency else None


@router.get("/announcements")
def announcements(user: CurrentUserDep, property_id: int | None = None, limit: int = 30):
    pid = member_property_id(user, property_id)
    staff_view = user.can_work(pid)
    rows = db.fetch_all(
        """
        SELECT a.announcement_id, a.title, a.body, a.priority, a.requires_ack, a.pinned,
               a.floor, a.created_at, u.first_name || ' ' || u.last_name AS author_name,
               ar.read_at, ar.acknowledged_at
        FROM announcements a
        JOIN users u ON u.user_id = a.author_id
        LEFT JOIN announcement_reads ar ON ar.announcement_id = a.announcement_id AND ar.user_id = %(uid)s
        WHERE a.property_id = %(pid)s AND a.deleted_at IS NULL
          AND (%(staff)s OR a.floor IS NULL OR a.floor = %(floor)s)
        ORDER BY a.pinned DESC, a.created_at DESC
        LIMIT %(limit)s
        """,
        {"uid": user.user_id, "pid": pid, "staff": staff_view,
         "floor": _audience_floor(user, pid), "limit": max(1, min(limit, 100))},
    )
    if staff_view and rows:
        stats = db.fetch_all(
            """
            SELECT a.announcement_id,
                   (SELECT count(*) FROM students s JOIN rooms r ON r.room_id = s.room_id
                    WHERE r.property_id = a.property_id AND s.place_id IS NOT NULL
                      AND (a.floor IS NULL OR r.floor = a.floor))::int AS audience,
                   count(ar.user_id)::int AS reads,
                   count(ar.acknowledged_at)::int AS acks
            FROM announcements a
            LEFT JOIN announcement_reads ar ON ar.announcement_id = a.announcement_id
            WHERE a.announcement_id = ANY(%s)
            GROUP BY a.announcement_id
            """,
            ([row["announcement_id"] for row in rows],),
        )
        by_id = {item["announcement_id"]: item for item in stats}
        for row in rows:
            row["stats"] = by_id.get(row["announcement_id"])
    return rows


def _visible_announcement(user, announcement_id: int) -> dict:
    row = db.fetch_one(
        "SELECT * FROM announcements WHERE announcement_id = %s AND deleted_at IS NULL",
        (announcement_id,),
    )
    if row is None:
        raise not_found("Оголошення не знайдено")
    member_property_id(user, row["property_id"])
    # Оголошення для поверху бачать лише мешканці цього поверху (і персонал).
    if row["floor"] is not None and not user.can_work(row["property_id"]):
        if user.residency is None or user.residency.floor != row["floor"]:
            raise not_found("Оголошення не знайдено")
    return row


@router.post("/announcements/{announcement_id}/read", status_code=204)
def mark_read(announcement_id: int, user: CurrentUserDep):
    _visible_announcement(user, announcement_id)
    db.execute(
        "INSERT INTO announcement_reads (announcement_id, user_id) VALUES (%s, %s) "
        "ON CONFLICT DO NOTHING",
        (announcement_id, user.user_id),
    )


@router.post("/announcements/{announcement_id}/ack", status_code=204)
def acknowledge(announcement_id: int, user: CurrentUserDep):
    row = _visible_announcement(user, announcement_id)
    if not row["requires_ack"]:
        raise conflict("Це оголошення не потребує підтвердження")
    db.execute(
        """
        INSERT INTO announcement_reads (announcement_id, user_id, acknowledged_at)
        VALUES (%s, %s, now())
        ON CONFLICT (announcement_id, user_id)
        DO UPDATE SET acknowledged_at = COALESCE(announcement_reads.acknowledged_at, now())
        """,
        (announcement_id, user.user_id),
    )


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    body: str = Field(min_length=3, max_length=10000)
    priority: str = Field(default="normal", pattern="^(normal|important|urgent)$")
    requires_ack: bool = False
    pinned: bool = False
    floor: int | None = Field(default=None, ge=-3, le=60)


@router.post("/staff/{property_id}/announcements", status_code=201)
def create_announcement(property_id: int, payload: AnnouncementIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        announcement_id = db.fetch_val(
            """
            INSERT INTO announcements (property_id, floor, title, body, priority, requires_ack,
                                       pinned, author_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING announcement_id
            """,
            (property_id, payload.floor, payload.title.strip(), payload.body.strip(),
             payload.priority, payload.requires_ack, payload.pinned, user.user_id),
        )
        if payload.priority != "normal" or payload.requires_ack:
            prefix = "Терміново: " if payload.priority == "urgent" else ""
            notify(property_resident_ids(property_id, payload.floor), "announcement",
                   prefix + payload.title.strip(), payload.body.strip()[:160], "/announcements")
        audit(user.user_id, property_id, "create", "announcement", announcement_id)
        return {"announcement_id": announcement_id}


@router.delete("/staff/{property_id}/announcements/{announcement_id}", status_code=204)
def delete_announcement(property_id: int, announcement_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    updated = db.execute(
        "UPDATE announcements SET deleted_at = now() WHERE announcement_id = %s AND property_id = %s "
        "AND deleted_at IS NULL",
        (announcement_id, property_id),
    )
    if not updated:
        raise not_found("Оголошення не знайдено")


@router.get("/staff/{property_id}/announcements/{announcement_id}/pending")
def pending_acknowledgements(property_id: int, announcement_id: int, user: CurrentUserDep):
    """Мешканці, які ще не підтвердили ознайомлення (або не прочитали)."""
    require_manage(user, property_id)
    row = db.fetch_one(
        "SELECT floor, requires_ack FROM announcements WHERE announcement_id = %s AND property_id = %s",
        (announcement_id, property_id),
    )
    if row is None:
        raise not_found("Оголошення не знайдено")
    column = "acknowledged_at" if row["requires_ack"] else "read_at"
    return db.fetch_all(
        f"""
        SELECT u.user_id, u.first_name, u.last_name, r.room_number, r.floor
        FROM students s
        JOIN users u ON u.user_id = s.user_id
        JOIN rooms r ON r.room_id = s.room_id
        LEFT JOIN announcement_reads ar ON ar.announcement_id = %s AND ar.user_id = u.user_id
        WHERE r.property_id = %s AND s.place_id IS NOT NULL
          AND (%s::int IS NULL OR r.floor = %s::int)
          AND ar.{column} IS NULL
        ORDER BY r.floor, r.room_number
        """,
        (announcement_id, property_id, row["floor"], row["floor"]),
    )


@router.post("/staff/{property_id}/announcements/{announcement_id}/remind", status_code=204)
def remind_pending(property_id: int, announcement_id: int, user: CurrentUserDep):
    pending = pending_acknowledgements(property_id, announcement_id, user)
    title = db.fetch_val("SELECT title FROM announcements WHERE announcement_id = %s", (announcement_id,))
    notify([row["user_id"] for row in pending], "announcement", f"Нагадування: {title}",
           "Будь ласка, ознайомтеся з оголошенням адміністрації.", "/announcements")


# --- Події --------------------------------------------------------------------

@router.get("/events")
def events(user: CurrentUserDep, property_id: int | None = None, past: bool = False):
    pid = member_property_id(user, property_id)
    return db.fetch_all(
        f"""
        SELECT e.event_id, e.title, e.description, e.location, e.starts_at, e.ends_at,
               e.capacity, e.cancelled_at, u.first_name || ' ' || u.last_name AS organizer,
               (SELECT count(*) FROM event_rsvps r WHERE r.event_id = e.event_id)::int AS going,
               EXISTS (SELECT 1 FROM event_rsvps r WHERE r.event_id = e.event_id
                       AND r.user_id = %s) AS is_going
        FROM events e JOIN users u ON u.user_id = e.created_by
        WHERE e.property_id = %s AND COALESCE(e.ends_at, e.starts_at) {'<' if past else '>='} now()
        ORDER BY e.starts_at {'DESC' if past else 'ASC'}
        LIMIT 50
        """,
        (user.user_id, pid),
    )


@router.post("/events/{event_id}/rsvp", status_code=204)
def rsvp(event_id: int, user: CurrentUserDep):
    with db.transaction():
        # Блокуємо подію, щоб не перевищити місткість при одночасних реєстраціях.
        event = db.fetch_one("SELECT * FROM events WHERE event_id = %s FOR UPDATE", (event_id,))
        if event is None:
            raise not_found("Подію не знайдено")
        member_property_id(user, event["property_id"])
        if event["cancelled_at"] is not None:
            raise conflict("Подію скасовано")
        if (event["ends_at"] or event["starts_at"]) < datetime.now(event["starts_at"].tzinfo):
            raise conflict("Подія вже минула")
        if db.fetch_val("SELECT 1 FROM event_rsvps WHERE event_id = %s AND user_id = %s",
                        (event_id, user.user_id)):
            return
        if event["capacity"] is not None:
            going = db.fetch_val("SELECT count(*) FROM event_rsvps WHERE event_id = %s", (event_id,))
            if going >= event["capacity"]:
                raise conflict("Місць більше немає")
        db.execute("INSERT INTO event_rsvps (event_id, user_id) VALUES (%s, %s)", (event_id, user.user_id))


@router.delete("/events/{event_id}/rsvp", status_code=204)
def cancel_rsvp(event_id: int, user: CurrentUserDep):
    db.execute("DELETE FROM event_rsvps WHERE event_id = %s AND user_id = %s", (event_id, user.user_id))


class EventIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    description: str = Field(default="", max_length=5000)
    location: str = Field(default="", max_length=200)
    starts_at: datetime
    ends_at: datetime | None = None
    capacity: int | None = Field(default=None, ge=1, le=5000)


@router.post("/staff/{property_id}/events", status_code=201)
def create_event(property_id: int, payload: EventIn, user: CurrentUserDep):
    require_manage(user, property_id)
    if payload.ends_at and payload.ends_at <= payload.starts_at:
        raise ValueError("Завершення має бути пізніше за початок")
    with db.transaction():
        event_id = db.fetch_val(
            """
            INSERT INTO events (property_id, title, description, location, starts_at, ends_at,
                                capacity, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING event_id
            """,
            (property_id, payload.title.strip(), payload.description.strip(), payload.location.strip(),
             payload.starts_at, payload.ends_at, payload.capacity, user.user_id),
        )
        notify(property_resident_ids(property_id), "event", f"Нова подія: {payload.title.strip()}",
               payload.location.strip(), "/community")
        return {"event_id": event_id}


@router.post("/staff/{property_id}/events/{event_id}/cancel", status_code=204)
def cancel_event(property_id: int, event_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        title = db.fetch_val(
            "UPDATE events SET cancelled_at = now() WHERE event_id = %s AND property_id = %s "
            "AND cancelled_at IS NULL RETURNING title",
            (event_id, property_id),
        )
        if title is None:
            raise not_found("Подію не знайдено")
        attendees = [r["user_id"] for r in db.fetch_all(
            "SELECT user_id FROM event_rsvps WHERE event_id = %s", (event_id,))]
        notify(attendees, "event", f"Подію скасовано: {title}", "", "/community")


# --- Барахолка ------------------------------------------------------------------

class MarketIn(BaseModel):
    kind: str = Field(pattern="^(give|sell|want)$")
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    price: float | None = Field(default=None, ge=0, le=1000000)
    contact: str = Field(default="", max_length=120)
    media_ids: list[int] = Field(default_factory=list, max_length=4)


@router.get("/market")
def market(user: CurrentUserDep, kind: str | None = None, property_id: int | None = None):
    pid = member_property_id(user, property_id)
    rows = db.fetch_all(
        """
        SELECT i.item_id, i.kind, i.title, i.description, i.price, i.contact, i.status,
               i.created_at, i.author_id, u.first_name || ' ' || left(u.last_name, 1) || '.' AS author_name,
               r.room_number AS author_room, m.storage_key AS avatar_key
        FROM market_items i
        JOIN users u ON u.user_id = i.author_id
        LEFT JOIN students s ON s.user_id = u.user_id
        LEFT JOIN rooms r ON r.room_id = s.room_id
        LEFT JOIN media m ON m.media_id = u.avatar_media_id
        WHERE i.property_id = %s AND i.status = 'active' AND (%s::text IS NULL OR i.kind = %s)
        ORDER BY i.created_at DESC LIMIT 100
        """,
        (pid, kind, kind),
    )
    photos = media_for("market", [row["item_id"] for row in rows])
    for row in rows:
        row["photos"] = photos.get(row["item_id"], [])
        row["avatar_url"] = media_url(row.pop("avatar_key"))
        row["is_mine"] = row["author_id"] == user.user_id
    return rows


@router.post("/market", status_code=201)
def create_market_item(payload: MarketIn, user: CurrentUserDep):
    residency = require_resident(user)
    if payload.kind != "sell" and payload.price is not None:
        raise ValueError("Ціну вказують лише для продажу")
    with db.transaction():
        item_id = db.fetch_val(
            """
            INSERT INTO market_items (property_id, author_id, kind, title, description, price, contact)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING item_id
            """,
            (residency.property_id, user.user_id, payload.kind, payload.title.strip(),
             payload.description.strip(), payload.price, payload.contact.strip()),
        )
        attach(payload.media_ids, "market", item_id, user.user_id)
        return {"item_id": item_id}


@router.post("/market/{item_id}/close", status_code=204)
def close_market_item(item_id: int, user: CurrentUserDep):
    item = db.fetch_one("SELECT author_id, property_id FROM market_items WHERE item_id = %s", (item_id,))
    if item is None:
        raise not_found("Оголошення не знайдено")
    if item["author_id"] != user.user_id and not user.can_manage(item["property_id"]):
        raise forbidden("Закрити оголошення може лише автор або адміністрація")
    db.execute("UPDATE market_items SET status = 'closed' WHERE item_id = %s", (item_id,))

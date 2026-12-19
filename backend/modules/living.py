"""Побутові сервіси: посилки, бронювання спільних приміщень, реєстрація гостей."""
import secrets
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import KYIV, audit, notify, now_kyiv, property_staff_ids
from backend.deps import (
    CurrentUserDep,
    conflict,
    forbidden,
    member_property_id,
    not_found,
    require_manage,
    require_resident,
)

router = APIRouter(prefix="/api", tags=["living"])

CARRIER_LABELS = {
    "nova_poshta": "Нова Пошта",
    "ukrposhta": "Укрпошта",
    "meest": "Meest",
    "other": "Інша служба",
}


# --- Посилки -------------------------------------------------------------------

@router.get("/parcels")
def my_parcels(user: CurrentUserDep):
    return db.fetch_all(
        """
        SELECT parcel_id, carrier, tracking_number, note, pickup_code, status, received_at,
               collected_at
        FROM parcels WHERE recipient_id = %s
        ORDER BY status <> 'awaiting', received_at DESC LIMIT 50
        """,
        (user.user_id,),
    )


@router.get("/staff/{property_id}/parcels")
def staff_parcels(property_id: int, user: CurrentUserDep, status: str = "awaiting", q: str | None = None):
    require_manage(user, property_id)
    return db.fetch_all(
        """
        SELECT p.parcel_id, p.carrier, p.tracking_number, p.note, p.status, p.received_at,
               p.collected_at, u.user_id, u.first_name || ' ' || u.last_name AS recipient_name,
               r.room_number
        FROM parcels p
        JOIN users u ON u.user_id = p.recipient_id
        LEFT JOIN students s ON s.user_id = u.user_id
        LEFT JOIN rooms r ON r.room_id = s.room_id
        WHERE p.property_id = %(pid)s AND p.status = %(status)s
          AND (%(q)s::text IS NULL OR u.first_name || ' ' || u.last_name ILIKE %(like)s
               OR p.tracking_number ILIKE %(like)s OR r.room_number = %(q)s)
        ORDER BY p.received_at DESC LIMIT 200
        """,
        {"pid": property_id, "status": status, "q": q or None, "like": f"%{q}%" if q else None},
    )


class ParcelIn(BaseModel):
    recipient_id: int
    carrier: str = Field(pattern="^(nova_poshta|ukrposhta|meest|other)$")
    tracking_number: str = Field(default="", max_length=40)
    note: str = Field(default="", max_length=300)


@router.post("/staff/{property_id}/parcels", status_code=201)
def register_parcel(property_id: int, payload: ParcelIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        is_resident = db.fetch_val(
            "SELECT 1 FROM students s JOIN rooms r ON r.room_id = s.room_id "
            "WHERE s.user_id = %s AND r.property_id = %s AND s.place_id IS NOT NULL",
            (payload.recipient_id, property_id),
        )
        if not is_resident:
            raise ValueError("Отримувач не проживає в цій резиденції")
        code = f"{secrets.randbelow(10000):04d}"
        parcel_id = db.fetch_val(
            """
            INSERT INTO parcels (property_id, recipient_id, carrier, tracking_number, note,
                                 pickup_code, received_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING parcel_id
            """,
            (property_id, payload.recipient_id, payload.carrier, payload.tracking_number.strip(),
             payload.note.strip(), code, user.user_id),
        )
        notify(payload.recipient_id, "parcel", "На вас чекає посилка",
               f"{CARRIER_LABELS[payload.carrier]}. Код видачі: {code}", "/parcels")
        return {"parcel_id": parcel_id}


class HandoverIn(BaseModel):
    code: str = Field(pattern=r"^\d{4}$")


@router.post("/staff/{property_id}/parcels/{parcel_id}/handover", status_code=204)
def hand_over_parcel(property_id: int, parcel_id: int, payload: HandoverIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        parcel = db.fetch_one(
            "SELECT * FROM parcels WHERE parcel_id = %s AND property_id = %s FOR UPDATE",
            (parcel_id, property_id),
        )
        if parcel is None or parcel["status"] != "awaiting":
            raise not_found("Посилку не знайдено серед тих, що очікують")
        if not secrets.compare_digest(parcel["pickup_code"], payload.code):
            raise ValueError("Невірний код видачі")
        db.execute(
            "UPDATE parcels SET status = 'collected', collected_at = now(), handed_by = %s "
            "WHERE parcel_id = %s",
            (user.user_id, parcel_id),
        )


@router.post("/staff/{property_id}/parcels/{parcel_id}/return", status_code=204)
def return_parcel(property_id: int, parcel_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    updated = db.execute(
        "UPDATE parcels SET status = 'returned' WHERE parcel_id = %s AND property_id = %s "
        "AND status = 'awaiting'",
        (parcel_id, property_id),
    )
    if not updated:
        raise not_found("Посилку не знайдено")


# --- Спільні приміщення --------------------------------------------------------

FACILITY_FIELDS = """facility_id, property_id, name, kind, floor, slot_minutes, opens_at,
                     closes_at, max_active_per_user, is_active"""
BOOKING_HORIZON_DAYS = 7


@router.get("/facilities")
def facilities(user: CurrentUserDep, property_id: int | None = None):
    pid = member_property_id(user, property_id)
    return db.fetch_all(
        f"SELECT {FACILITY_FIELDS} FROM facilities WHERE property_id = %s AND is_active "
        "ORDER BY kind, name",
        (pid,),
    )


def _facility(user, facility_id: int) -> dict:
    row = db.fetch_one(f"SELECT {FACILITY_FIELDS} FROM facilities WHERE facility_id = %s", (facility_id,))
    if row is None or not row["is_active"]:
        raise not_found("Приміщення не знайдено")
    member_property_id(user, row["property_id"])
    return row


def _slot_starts(facility: dict, day: date) -> list[datetime]:
    start = datetime.combine(day, facility["opens_at"], tzinfo=KYIV)
    end = datetime.combine(day, facility["closes_at"], tzinfo=KYIV)
    step = timedelta(minutes=facility["slot_minutes"])
    slots = []
    while start + step <= end:
        slots.append(start)
        start += step
    return slots


@router.get("/facilities/{facility_id}/slots")
def facility_slots(facility_id: int, day: date, user: CurrentUserDep):
    facility = _facility(user, facility_id)
    bookings = db.fetch_all(
        """
        SELECT b.booking_id, b.starts_at, b.ends_at, b.user_id,
               u.first_name || ' ' || left(u.last_name, 1) || '.' AS booked_by
        FROM facility_bookings b JOIN users u ON u.user_id = b.user_id
        WHERE b.facility_id = %s AND b.status = 'active'
          AND b.starts_at < %s AND b.ends_at > %s
        """,
        (facility_id, datetime.combine(day + timedelta(days=1), time(), tzinfo=KYIV),
         datetime.combine(day, time(), tzinfo=KYIV)),
    )
    now = now_kyiv()
    staff = user.can_work(facility["property_id"])
    result = []
    for start in _slot_starts(facility, day):
        end = start + timedelta(minutes=facility["slot_minutes"])
        booking = next((b for b in bookings if b["starts_at"] < end and b["ends_at"] > start), None)
        if booking and booking["user_id"] == user.user_id:
            state = "mine"
        elif booking:
            state = "booked"
        elif end <= now:
            state = "past"
        else:
            state = "free"
        result.append({
            "starts_at": start, "ends_at": end, "state": state,
            "booking_id": booking["booking_id"] if booking and (state == "mine" or staff) else None,
            "booked_by": booking["booked_by"] if booking and staff else None,
        })
    return {"facility": facility, "day": day, "slots": result}


class BookingIn(BaseModel):
    starts_at: datetime


@router.post("/facilities/{facility_id}/bookings", status_code=201)
def book_facility(facility_id: int, payload: BookingIn, user: CurrentUserDep):
    residency = require_resident(user)
    facility = _facility(user, facility_id)
    if facility["property_id"] != residency.property_id:
        raise forbidden("Бронювати можна приміщення лише своєї резиденції")
    starts_at = payload.starts_at.astimezone(KYIV)
    if starts_at not in _slot_starts(facility, starts_at.date()):
        raise ValueError("Оберіть слот із розкладу")
    ends_at = starts_at + timedelta(minutes=facility["slot_minutes"])
    now = now_kyiv()
    if ends_at <= now:
        raise ValueError("Цей час уже минув")
    if starts_at > now + timedelta(days=BOOKING_HORIZON_DAYS):
        raise ValueError(f"Бронювати можна не більше ніж на {BOOKING_HORIZON_DAYS} днів наперед")
    with db.transaction():
        # Серіалізуємо бронювання користувача, щоб ліміт не обійшли паралельними запитами.
        db.execute("SELECT pg_advisory_xact_lock(7, %s)", (user.user_id,))
        active = db.fetch_val(
            """
            SELECT count(*) FROM facility_bookings b JOIN facilities f ON f.facility_id = b.facility_id
            WHERE b.user_id = %s AND b.status = 'active' AND b.ends_at > now() AND f.kind = %s
            """,
            (user.user_id, facility["kind"]),
        )
        if active >= facility["max_active_per_user"]:
            raise conflict(f"Можна мати не більше {facility['max_active_per_user']} активних бронювань "
                           "цього типу. Скасуйте одне з наявних.")
        if db.fetch_val(
            "SELECT 1 FROM facility_bookings WHERE facility_id = %s AND status = 'active' "
            "AND tstzrange(starts_at, ends_at) && tstzrange(%s, %s)",
            (facility_id, starts_at, ends_at),
        ):
            raise conflict("Цей слот уже зайнятий")
        # Обмеження EXCLUDE у базі гарантує відсутність перетинів навіть при гонці.
        booking_id = db.fetch_val(
            "INSERT INTO facility_bookings (facility_id, user_id, starts_at, ends_at) "
            "VALUES (%s, %s, %s, %s) RETURNING booking_id",
            (facility_id, user.user_id, starts_at, ends_at),
        )
        return {"booking_id": booking_id, "starts_at": starts_at, "ends_at": ends_at}


@router.get("/facilities/bookings/my")
def my_bookings(user: CurrentUserDep):
    return db.fetch_all(
        """
        SELECT b.booking_id, b.starts_at, b.ends_at, f.facility_id, f.name, f.kind
        FROM facility_bookings b JOIN facilities f ON f.facility_id = b.facility_id
        WHERE b.user_id = %s AND b.status = 'active' AND b.ends_at > now()
        ORDER BY b.starts_at
        """,
        (user.user_id,),
    )


@router.delete("/facilities/bookings/{booking_id}", status_code=204)
def cancel_booking(booking_id: int, user: CurrentUserDep):
    row = db.fetch_one(
        "SELECT b.user_id, f.property_id FROM facility_bookings b "
        "JOIN facilities f ON f.facility_id = b.facility_id WHERE b.booking_id = %s",
        (booking_id,),
    )
    if row is None or (row["user_id"] != user.user_id and not user.can_manage(row["property_id"])):
        raise not_found("Бронювання не знайдено")
    db.execute(
        "UPDATE facility_bookings SET status = 'cancelled' WHERE booking_id = %s AND status = 'active'",
        (booking_id,),
    )


class FacilityIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    kind: str = Field(pattern="^(laundry|dryer|kitchen|study_room|gym|other)$")
    floor: int | None = Field(default=None, ge=-3, le=60)
    slot_minutes: int = Field(default=60, ge=15, le=240)
    opens_at: time = time(8, 0)
    closes_at: time = time(22, 0)
    max_active_per_user: int = Field(default=2, ge=1, le=20)
    is_active: bool = True


@router.get("/staff/{property_id}/facilities")
def staff_facilities(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    return db.fetch_all(
        f"""
        SELECT {FACILITY_FIELDS},
               (SELECT count(*) FROM facility_bookings b WHERE b.facility_id = f.facility_id
                AND b.status = 'active' AND b.starts_at::date = CURRENT_DATE)::int AS bookings_today
        FROM facilities f WHERE property_id = %s ORDER BY kind, name
        """,
        (property_id,),
    )


@router.post("/staff/{property_id}/facilities", status_code=201)
def create_facility(property_id: int, payload: FacilityIn, user: CurrentUserDep):
    require_manage(user, property_id)
    if payload.closes_at <= payload.opens_at:
        raise ValueError("Час закриття має бути пізніше за відкриття")
    return {
        "facility_id": db.fetch_val(
            """
            INSERT INTO facilities (property_id, name, kind, floor, slot_minutes, opens_at, closes_at,
                                    max_active_per_user, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING facility_id
            """,
            (property_id, payload.name.strip(), payload.kind, payload.floor, payload.slot_minutes,
             payload.opens_at, payload.closes_at, payload.max_active_per_user, payload.is_active),
        )
    }


@router.put("/staff/{property_id}/facilities/{facility_id}", status_code=204)
def update_facility(property_id: int, facility_id: int, payload: FacilityIn, user: CurrentUserDep):
    require_manage(user, property_id)
    if payload.closes_at <= payload.opens_at:
        raise ValueError("Час закриття має бути пізніше за відкриття")
    updated = db.execute(
        """
        UPDATE facilities SET name = %s, kind = %s, floor = %s, slot_minutes = %s, opens_at = %s,
               closes_at = %s, max_active_per_user = %s, is_active = %s
        WHERE facility_id = %s AND property_id = %s
        """,
        (payload.name.strip(), payload.kind, payload.floor, payload.slot_minutes, payload.opens_at,
         payload.closes_at, payload.max_active_per_user, payload.is_active, facility_id, property_id),
    )
    if not updated:
        raise not_found("Приміщення не знайдено")


# --- Гості -----------------------------------------------------------------------

class GuestIn(BaseModel):
    guest_name: str = Field(min_length=3, max_length=100)
    guest_phone: str = Field(default="", max_length=20)
    starts_at: datetime
    ends_at: datetime
    overnight: bool = False


GUEST_SELECT = """
    SELECT g.visit_id, g.guest_name, g.guest_phone, g.starts_at, g.ends_at, g.overnight, g.status,
           g.staff_note, g.created_at, u.user_id AS host_id,
           u.first_name || ' ' || u.last_name AS host_name, r.room_number
    FROM guest_visits g
    JOIN users u ON u.user_id = g.host_id
    LEFT JOIN students s ON s.user_id = u.user_id
    LEFT JOIN rooms r ON r.room_id = s.room_id
"""


@router.get("/guests")
def my_guests(user: CurrentUserDep):
    return db.fetch_all(GUEST_SELECT + " WHERE g.host_id = %s ORDER BY g.starts_at DESC LIMIT 50",
                        (user.user_id,))


@router.post("/guests", status_code=201)
def register_guest(payload: GuestIn, user: CurrentUserDep):
    residency = require_resident(user)
    prop = db.fetch_one(
        "SELECT guest_hours_from, guest_hours_to, overnight_guest_limit FROM properties "
        "WHERE property_id = %s",
        (residency.property_id,),
    )
    starts = payload.starts_at.astimezone(KYIV)
    ends = payload.ends_at.astimezone(KYIV)
    if ends <= starts:
        raise ValueError("Час завершення має бути пізніше за початок")
    if starts < now_kyiv() - timedelta(minutes=15):
        raise ValueError("Не можна зареєструвати візит у минулому")
    if starts > now_kyiv() + timedelta(days=14):
        raise ValueError("Реєструвати гостей можна не більше ніж на 14 днів наперед")
    if payload.overnight:
        if ends - starts > timedelta(hours=36):
            raise ValueError("Ночівля може тривати не більше однієї ночі")
        if prop["overnight_guest_limit"] == 0:
            raise forbidden("У цій резиденції ночівля гостей не дозволена")
    else:
        if starts.date() != ends.date() or starts.time() < prop["guest_hours_from"] \
                or ends.time() > prop["guest_hours_to"]:
            raise ValueError(
                f"Денні візити можливі з {prop['guest_hours_from']:%H:%M} до {prop['guest_hours_to']:%H:%M}. "
                "Для довшого візиту оберіть «з ночівлею»."
            )
    with db.transaction():
        if payload.overnight:
            db.execute("SELECT pg_advisory_xact_lock(8, %s)", (user.user_id,))
            used = db.fetch_val(
                """
                SELECT count(*) FROM guest_visits
                WHERE host_id = %s AND overnight
                  AND status IN ('pending', 'approved', 'checked_in', 'checked_out')
                  AND date_trunc('month', starts_at) = date_trunc('month', %s::timestamptz)
                """,
                (user.user_id, starts),
            )
            if used >= prop["overnight_guest_limit"]:
                raise conflict(f"Ліміт ночівель на місяць ({prop['overnight_guest_limit']}) вичерпано")
        status = "pending" if payload.overnight else "approved"
        visit_id = db.fetch_val(
            """
            INSERT INTO guest_visits (property_id, host_id, guest_name, guest_phone, starts_at,
                                      ends_at, overnight, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING visit_id
            """,
            (residency.property_id, user.user_id, " ".join(payload.guest_name.split()),
             payload.guest_phone.strip(), starts, ends, payload.overnight, status),
        )
        if payload.overnight:
            notify(property_staff_ids(residency.property_id), "guest", "Запит на ночівлю гостя",
                   f"{user.full_name}, кімната {residency.room_number}: {payload.guest_name}",
                   "/staff/guests")
        return {"visit_id": visit_id, "status": status}


@router.post("/guests/{visit_id}/cancel", status_code=204)
def cancel_guest(visit_id: int, user: CurrentUserDep):
    updated = db.execute(
        "UPDATE guest_visits SET status = 'cancelled' WHERE visit_id = %s AND host_id = %s "
        "AND status IN ('pending', 'approved')",
        (visit_id, user.user_id),
    )
    if not updated:
        raise not_found("Активний візит не знайдено")


@router.get("/staff/{property_id}/guests")
def staff_guests(property_id: int, user: CurrentUserDep, day: date | None = None, pending: bool = False):
    require_manage(user, property_id)
    if pending:
        return db.fetch_all(
            GUEST_SELECT + " WHERE g.property_id = %s AND g.status = 'pending' ORDER BY g.starts_at",
            (property_id,),
        )
    day = day or now_kyiv().date()
    return db.fetch_all(
        GUEST_SELECT + """
        WHERE g.property_id = %s AND g.status NOT IN ('cancelled', 'rejected')
          AND g.starts_at < %s AND g.ends_at > %s
        ORDER BY g.starts_at
        """,
        (property_id, datetime.combine(day + timedelta(days=1), time(), tzinfo=KYIV),
         datetime.combine(day, time(), tzinfo=KYIV)),
    )


class GuestActionIn(BaseModel):
    action: str = Field(pattern="^(approve|reject|check_in|check_out)$")
    note: str = Field(default="", max_length=500)


GUEST_TRANSITIONS = {
    "approve": ({"pending"}, "approved"),
    "reject": ({"pending", "approved"}, "rejected"),
    "check_in": ({"approved"}, "checked_in"),
    "check_out": ({"checked_in"}, "checked_out"),
}


@router.post("/staff/{property_id}/guests/{visit_id}", status_code=204)
def guest_action(property_id: int, visit_id: int, payload: GuestActionIn, user: CurrentUserDep):
    require_manage(user, property_id)
    allowed, new_status = GUEST_TRANSITIONS[payload.action]
    with db.transaction():
        visit = db.fetch_one(
            "SELECT * FROM guest_visits WHERE visit_id = %s AND property_id = %s FOR UPDATE",
            (visit_id, property_id),
        )
        if visit is None:
            raise not_found("Візит не знайдено")
        if visit["status"] not in allowed:
            raise conflict("Дія недоступна для поточного стану візиту")
        db.execute(
            "UPDATE guest_visits SET status = %s, staff_note = %s, decided_by = %s, decided_at = now() "
            "WHERE visit_id = %s",
            (new_status, payload.note.strip(), user.user_id, visit_id),
        )
        if payload.action in ("approve", "reject"):
            title = "Ночівлю гостя погоджено" if payload.action == "approve" else "Візит гостя відхилено"
            notify(visit["host_id"], "guest", title,
                   f"{visit['guest_name']}. {payload.note.strip()}".strip(), "/guests")
        audit(user.user_id, property_id, payload.action, "guest_visit", visit_id)

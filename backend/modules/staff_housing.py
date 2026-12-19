"""Робота персоналу з житлом: черга заявок, пропозиції, заселення, виселення,
підтвердження мешканців, кімнати, типи кімнат, періоди, налаштування резиденції.
"""
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import audit, media_url, notify
from backend.deps import CurrentUserDep, conflict, not_found, require_manage
from backend.modules.housing_common import FREE_PLACES_SQL, PRIORITY_SQL, expire_offers
from backend.modules.media import attach, media_for

router = APIRouter(prefix="/api/staff/{property_id}", tags=["staff: housing"])


# --- Черга заявок -----------------------------------------------------------

@router.get("/applications")
def application_queue(property_id: int, user: CurrentUserDep, status: str = "active"):
    require_manage(user, property_id)
    expire_offers()
    statuses = {
        "active": ["submitted", "offered", "accepted", "signed"],
        "submitted": ["submitted"],
        "offered": ["offered", "accepted"],
        "signed": ["signed"],
        "closed": ["checked_in", "declined", "rejected", "cancelled", "expired"],
    }.get(status, ["submitted"])
    rows = db.fetch_all(
        f"""
        SELECT a.application_id, a.status, a.benefits, a.benefits_verified, a.home_city,
               a.distance_km, a.message, a.offer_expires_at, a.staff_note, a.rejection_reason,
               a.created_at, a.room_type_id, t.name AS room_type_name,
               ap.name AS period_name, ap.period_id,
               u.user_id, u.first_name, u.last_name, u.email, u.phone, u.university,
               u.faculty, u.study_year,
               r.room_number AS offered_room, rp.place_number AS offered_place,
               c.contract_id, c.status AS contract_status,
               {PRIORITY_SQL} AS priority_score,
               RANK() OVER (
                   PARTITION BY a.period_id, a.status = 'submitted'
                   ORDER BY {PRIORITY_SQL} DESC, a.created_at
               ) AS queue_position
        FROM housing_applications a
        JOIN users u ON u.user_id = a.user_id
        JOIN academic_periods ap ON ap.period_id = a.period_id
        LEFT JOIN room_types t ON t.room_type_id = a.room_type_id
        LEFT JOIN room_places rp ON rp.place_id = a.offered_place_id
        LEFT JOIN rooms r ON r.room_id = rp.room_id
        LEFT JOIN contracts c ON c.application_id = a.application_id
        WHERE a.property_id = %s AND a.status = ANY(%s)
        ORDER BY a.status <> 'signed', a.status <> 'submitted', priority_score DESC, a.created_at
        """,
        (property_id, statuses),
    )
    docs = media_for("application", [row["application_id"] for row in rows])
    for row in rows:
        row["documents"] = docs.get(row["application_id"], [])
        if row["status"] != "submitted":
            row["queue_position"] = None
    return rows


def _locked_application(property_id: int, application_id: int) -> dict:
    row = db.fetch_one(
        "SELECT * FROM housing_applications WHERE application_id = %s AND property_id = %s FOR UPDATE",
        (application_id, property_id),
    )
    if row is None:
        raise not_found("Заявку не знайдено")
    return row


class VerifyIn(BaseModel):
    verified: bool
    staff_note: str = Field(default="", max_length=1000)


@router.post("/applications/{application_id}/verify", status_code=204)
def verify_benefits(property_id: int, application_id: int, payload: VerifyIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        _locked_application(property_id, application_id)
        db.execute(
            "UPDATE housing_applications SET benefits_verified = %s, staff_note = %s, "
            "updated_at = now() WHERE application_id = %s",
            (payload.verified, payload.staff_note.strip(), application_id),
        )
        audit(user.user_id, property_id, "verify_benefits", "application", application_id,
              verified=payload.verified)


@router.get("/applications/{application_id}/free-places")
def free_places_for(property_id: int, application_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    expire_offers()
    app = db.fetch_one(
        "SELECT room_type_id FROM housing_applications WHERE application_id = %s AND property_id = %s",
        (application_id, property_id),
    )
    if app is None:
        raise not_found("Заявку не знайдено")
    return db.fetch_all(
        f"""
        WITH free AS ({FREE_PLACES_SQL})
        SELECT f.place_id, f.place_number, f.room_id, f.room_number, f.floor,
               t.name AS room_type_name, t.price_month,
               (f.room_type_id IS NOT DISTINCT FROM %s) AS matches_preference
        FROM free f LEFT JOIN room_types t ON t.room_type_id = f.room_type_id
        WHERE f.property_id = %s
        ORDER BY matches_preference DESC, f.floor NULLS LAST, f.room_number, f.place_number
        """,
        (app["room_type_id"], property_id),
    )


class OfferIn(BaseModel):
    place_id: int
    hours: int = Field(default=72, ge=12, le=336)


@router.post("/applications/{application_id}/offer", status_code=204)
def make_offer(property_id: int, application_id: int, payload: OfferIn, user: CurrentUserDep):
    require_manage(user, property_id)
    expire_offers()
    with db.transaction():
        app = _locked_application(property_id, application_id)
        if app["status"] != "submitted":
            raise conflict("Пропозицію можна зробити лише для нової заявки")
        # Блокуємо місце, щоб два коменданти не запропонували його одночасно.
        place = db.fetch_one(
            """
            SELECT rp.place_id FROM room_places rp JOIN rooms r ON r.room_id = rp.room_id
            WHERE rp.place_id = %s AND r.property_id = %s FOR UPDATE OF rp
            """,
            (payload.place_id, property_id),
        )
        if place is None:
            raise not_found("Місце не знайдено в цій резиденції")
        if not db.fetch_val(
            f"SELECT 1 FROM ({FREE_PLACES_SQL}) f WHERE f.place_id = %s", (payload.place_id,)
        ):
            raise conflict("Це місце вже зайняте або запропоноване іншому")
        expires = datetime.now(timezone.utc) + timedelta(hours=payload.hours)
        db.execute(
            """
            UPDATE housing_applications
            SET status = 'offered', offered_place_id = %s, offer_expires_at = %s,
                decided_by = %s, decided_at = now(), updated_at = now()
            WHERE application_id = %s
            """,
            (payload.place_id, expires, user.user_id, application_id),
        )
        notify(
            app["user_id"],
            "application",
            "Вам запропоновано місце!",
            f"Підтвердіть пропозицію протягом {payload.hours} год, інакше місце передадуть іншому.",
            "/applications",
        )
        audit(user.user_id, property_id, "offer", "application", application_id,
              place_id=payload.place_id)


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


@router.post("/applications/{application_id}/reject", status_code=204)
def reject_application(property_id: int, application_id: int, payload: RejectIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        app = _locked_application(property_id, application_id)
        if app["status"] not in ("submitted", "offered"):
            raise conflict("Цю заявку вже не можна відхилити")
        db.execute(
            """
            UPDATE housing_applications SET status = 'rejected', rejection_reason = %s,
                   decided_by = %s, decided_at = now(), updated_at = now()
            WHERE application_id = %s
            """,
            (payload.reason.strip(), user.user_id, application_id),
        )
        notify(app["user_id"], "application", "Заявку відхилено", payload.reason.strip(), "/applications")
        audit(user.user_id, property_id, "reject", "application", application_id, reason=payload.reason)


def _settle(student_id: int, place_id: int, actor_id: int, reason: str,
            source: str, contract_id: int | None = None) -> int:
    """Поселяє (або переселяє) мешканця на місце в межах поточної транзакції."""
    db.execute("SELECT 1 FROM students WHERE student_id = %s FOR UPDATE", (student_id,))
    place = db.fetch_one(
        """
        SELECT rp.place_id, rp.room_id, rp.place_number, rp.is_available AS place_open,
               r.capacity, r.is_available AS room_open
        FROM room_places rp JOIN rooms r ON r.room_id = rp.room_id
        WHERE rp.place_id = %s FOR UPDATE OF rp
        """,
        (place_id,),
    )
    if place is None:
        raise not_found("Місце не знайдено")
    if place["place_number"] > place["capacity"] or not place["room_open"] or not place["place_open"]:
        raise conflict("Місце закрите для поселення")
    occupant = db.fetch_val(
        "SELECT student_id FROM students WHERE place_id = %s AND student_id <> %s",
        (place_id, student_id),
    )
    if occupant:
        raise conflict("Це місце вже зайняте")
    reserved_for_other = db.fetch_val(
        """
        SELECT 1 FROM housing_applications a
        WHERE a.offered_place_id = %s AND a.status IN ('offered', 'accepted', 'signed')
          AND a.user_id <> (SELECT user_id FROM students WHERE student_id = %s)
        """,
        (place_id, student_id),
    )
    if reserved_for_other:
        raise conflict("Це місце зарезервоване за іншою заявкою")
    db.execute(
        """
        UPDATE residencies SET ended_at = now(), ended_by = %s, end_reason = 'Переселення'
        WHERE student_id = %s AND ended_at IS NULL
        """,
        (actor_id, student_id),
    )
    residency_id = db.fetch_val(
        """
        INSERT INTO residencies (student_id, room_id, place_id, started_by, start_reason,
                                 contract_id, source)
        VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING residency_id
        """,
        (student_id, place["room_id"], place_id, actor_id, reason, contract_id, source),
    )
    db.execute(
        "UPDATE students SET room_id = %s, place_id = %s, status = 'enrolled' WHERE student_id = %s",
        (place["room_id"], place_id, student_id),
    )
    return residency_id


def _student_id(user_id: int) -> int:
    student_id = db.fetch_val("SELECT student_id FROM students WHERE user_id = %s", (user_id,))
    if student_id is None:
        student_id = db.fetch_val(
            "INSERT INTO students (user_id) VALUES (%s) RETURNING student_id", (user_id,)
        )
    return student_id


@router.post("/applications/{application_id}/check-in")
def check_in(property_id: int, application_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        app = _locked_application(property_id, application_id)
        if app["status"] != "signed":
            raise conflict("Заселити можна лише після підписання договору")
        contract_id = db.fetch_val(
            "SELECT contract_id FROM contracts WHERE application_id = %s AND status = 'signed'",
            (application_id,),
        )
        student_id = _student_id(app["user_id"])
        residency_id = _settle(
            student_id, app["offered_place_id"], user.user_id,
            "Заселення за договором", "application", contract_id,
        )
        db.execute(
            "UPDATE housing_applications SET status = 'checked_in', updated_at = now() "
            "WHERE application_id = %s",
            (application_id,),
        )
        notify(
            app["user_id"],
            "tenancy",
            "Ласкаво просимо додому!",
            "Вас заселено. Заповніть акт стану кімнати протягом 7 днів.",
            "/tenancy",
        )
        audit(user.user_id, property_id, "check_in", "application", application_id,
              residency_id=residency_id)
        return {"residency_id": residency_id}


# --- Мешканці ---------------------------------------------------------------

@router.get("/residents")
def residents(property_id: int, user: CurrentUserDep, q: str | None = None,
              floor: int | None = None, limit: int = 50, offset: int = 0):
    require_manage(user, property_id)
    limit = max(1, min(limit, 200))
    rows = db.fetch_all(
        """
        SELECT s.student_id, u.user_id, u.first_name, u.last_name, u.email, u.phone,
               u.university, u.faculty, u.study_year,
               r.room_id, r.room_number, r.floor, rp.place_number, h.started_at,
               h.source, m.storage_key AS avatar_key,
               count(*) OVER () AS total_count
        FROM students s
        JOIN users u ON u.user_id = s.user_id
        JOIN room_places rp ON rp.place_id = s.place_id
        JOIN rooms r ON r.room_id = rp.room_id
        LEFT JOIN residencies h ON h.student_id = s.student_id AND h.ended_at IS NULL
        LEFT JOIN media m ON m.media_id = u.avatar_media_id
        WHERE r.property_id = %(pid)s
          AND (%(floor)s::int IS NULL OR r.floor = %(floor)s::int)
          AND (%(q)s::text IS NULL OR u.first_name || ' ' || u.last_name ILIKE %(like)s
               OR u.email ILIKE %(like)s OR r.room_number = %(q)s)
        ORDER BY r.floor NULLS LAST, r.room_number, rp.place_number
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        {"pid": property_id, "floor": floor, "q": q or None, "like": f"%{q}%" if q else None,
         "limit": limit, "offset": max(0, offset)},
    )
    for row in rows:
        row["avatar_url"] = media_url(row.pop("avatar_key"))
    return {"items": rows, "total": rows[0]["total_count"] if rows else 0}


def _resident_in(property_id: int, student_id: int) -> dict:
    row = db.fetch_one(
        """
        SELECT s.student_id, s.user_id, s.place_id FROM students s
        JOIN rooms r ON r.room_id = s.room_id
        WHERE s.student_id = %s AND r.property_id = %s FOR UPDATE OF s
        """,
        (student_id, property_id),
    )
    if row is None or row["place_id"] is None:
        raise not_found("Мешканця не знайдено в цій резиденції")
    return row


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


@router.post("/residents/{student_id}/check-out", status_code=204)
def check_out(property_id: int, student_id: int, payload: ReasonIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        resident = _resident_in(property_id, student_id)
        db.execute(
            "UPDATE residencies SET ended_at = now(), ended_by = %s, end_reason = %s "
            "WHERE student_id = %s AND ended_at IS NULL",
            (user.user_id, payload.reason.strip(), student_id),
        )
        db.execute("UPDATE students SET room_id = NULL, place_id = NULL WHERE student_id = %s", (student_id,))
        # Доступ до сервісів резиденції завершується разом із проживанням.
        db.execute(
            """
            UPDATE facility_bookings b SET status = 'cancelled'
            FROM facilities f
            WHERE f.facility_id = b.facility_id AND f.property_id = %s
              AND b.user_id = %s AND b.status = 'active' AND b.starts_at > now()
            """,
            (property_id, resident["user_id"]),
        )
        db.execute(
            "UPDATE guest_visits SET status = 'cancelled' WHERE host_id = %s AND property_id = %s "
            "AND status IN ('pending', 'approved') AND starts_at > now()",
            (resident["user_id"], property_id),
        )
        db.execute(
            "UPDATE contracts SET status = 'terminated' WHERE user_id = %s AND property_id = %s "
            "AND status = 'signed'",
            (resident["user_id"], property_id),
        )
        notify(
            resident["user_id"], "tenancy", "Проживання завершено",
            "Не забудьте знятися з реєстрації місця проживання (через «Дію» або ЦНАП).",
            "/tenancy",
        )
        audit(user.user_id, property_id, "check_out", "student", student_id, reason=payload.reason)


class MoveIn(BaseModel):
    place_id: int
    reason: str = Field(min_length=3, max_length=1000)


@router.post("/residents/{student_id}/move", status_code=204)
def move_resident(property_id: int, student_id: int, payload: MoveIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        resident = _resident_in(property_id, student_id)
        if not db.fetch_val(
            "SELECT 1 FROM room_places rp JOIN rooms r ON r.room_id = rp.room_id "
            "WHERE rp.place_id = %s AND r.property_id = %s",
            (payload.place_id, property_id),
        ):
            raise not_found("Місце не знайдено в цій резиденції")
        if resident["place_id"] == payload.place_id:
            raise conflict("Мешканець уже живе на цьому місці")
        contract_id = db.fetch_val(
            "SELECT contract_id FROM residencies WHERE student_id = %s AND ended_at IS NULL",
            (student_id,),
        )
        _settle(student_id, payload.place_id, user.user_id, payload.reason.strip(), "native", contract_id)
        notify(resident["user_id"], "tenancy", "Вас переселено", payload.reason.strip(), "/tenancy")
        audit(user.user_id, property_id, "move", "student", student_id, place_id=payload.place_id)


@router.get("/free-places")
def property_free_places(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    return db.fetch_all(
        f"""
        WITH free AS ({FREE_PLACES_SQL})
        SELECT f.place_id, f.place_number, f.room_number, f.floor, t.name AS room_type_name
        FROM free f LEFT JOIN room_types t ON t.room_type_id = f.room_type_id
        WHERE f.property_id = %s
        ORDER BY f.floor NULLS LAST, f.room_number, f.place_number
        """,
        (property_id,),
    )


# --- Підтвердження «я тут живу» ---------------------------------------------

@router.get("/claims")
def claims(property_id: int, user: CurrentUserDep, status: str = "pending"):
    require_manage(user, property_id)
    return db.fetch_all(
        """
        SELECT c.claim_id, c.room_number, c.note, c.status, c.created_at, c.rejection_reason,
               u.user_id, u.first_name, u.last_name, u.email, u.phone,
               (SELECT count(*) FROM room_places rp JOIN rooms r ON r.room_id = rp.room_id
                WHERE r.property_id = c.property_id AND r.room_number = c.room_number
                  AND rp.place_number <= r.capacity
                  AND NOT EXISTS (SELECT 1 FROM students s WHERE s.place_id = rp.place_id))::int
                 AS free_places_in_room
        FROM residency_claims c JOIN users u ON u.user_id = c.user_id
        WHERE c.property_id = %s AND c.status = %s
        ORDER BY c.created_at
        """,
        (property_id, status),
    )


class ClaimDecisionIn(BaseModel):
    approve: bool
    place_id: int | None = None
    reason: str = Field(default="", max_length=500)


@router.post("/claims/{claim_id}/decide", status_code=204)
def decide_claim(property_id: int, claim_id: int, payload: ClaimDecisionIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        claim = db.fetch_one(
            "SELECT * FROM residency_claims WHERE claim_id = %s AND property_id = %s FOR UPDATE",
            (claim_id, property_id),
        )
        if claim is None or claim["status"] != "pending":
            raise not_found("Активний запит не знайдено")
        if not payload.approve:
            reason = payload.reason.strip() or "Проживання не підтверджено"
            db.execute(
                "UPDATE residency_claims SET status = 'rejected', rejection_reason = %s, "
                "decided_by = %s, decided_at = now() WHERE claim_id = %s",
                (reason, user.user_id, claim_id),
            )
            notify(claim["user_id"], "claim", "Запит відхилено", reason, "/join")
            return
        place_id = payload.place_id
        if place_id is None:
            place_id = db.fetch_val(
                f"""
                SELECT f.place_id FROM ({FREE_PLACES_SQL}) f
                WHERE f.property_id = %s AND f.room_number = %s
                ORDER BY f.place_number LIMIT 1
                """,
                (property_id, claim["room_number"]),
            )
            if place_id is None:
                raise conflict("У цій кімнаті немає вільних місць. Оберіть місце вручну.")
        student_id = _student_id(claim["user_id"])
        _settle(student_id, place_id, user.user_id, "Підтвердження проживання", "claim")
        db.execute(
            "UPDATE residency_claims SET status = 'approved', decided_by = %s, decided_at = now() "
            "WHERE claim_id = %s",
            (user.user_id, claim_id),
        )
        notify(claim["user_id"], "claim", "Проживання підтверджено",
               "Тепер вам доступні чати, сервіси та оголошення гуртожитку.", "/")
        audit(user.user_id, property_id, "approve_claim", "claim", claim_id, place_id=place_id)


# --- Акти стану кімнат --------------------------------------------------------

@router.get("/condition-reports")
def condition_reports(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    rows = db.fetch_all(
        """
        SELECT cr.report_id, cr.items, cr.notes, cr.submitted_at, cr.reviewed_at,
               u.first_name, u.last_name, r.room_number,
               (SELECT count(*) FROM jsonb_array_elements(cr.items) i
                WHERE i->>'state' = 'issue')::int AS issues
        FROM condition_reports cr
        JOIN residencies h ON h.residency_id = cr.residency_id
        JOIN rooms r ON r.room_id = h.room_id
        JOIN users u ON u.user_id = cr.submitted_by
        WHERE r.property_id = %s
        ORDER BY cr.reviewed_at IS NOT NULL, cr.submitted_at DESC
        """,
        (property_id,),
    )
    photos = media_for("condition_report", [row["report_id"] for row in rows])
    for row in rows:
        row["photos"] = photos.get(row["report_id"], [])
    return rows


@router.post("/condition-reports/{report_id}/review", status_code=204)
def review_report(property_id: int, report_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    updated = db.execute(
        """
        UPDATE condition_reports cr SET reviewed_by = %s, reviewed_at = now()
        FROM residencies h JOIN rooms r ON r.room_id = h.room_id
        WHERE cr.report_id = %s AND h.residency_id = cr.residency_id AND r.property_id = %s
        """,
        (user.user_id, report_id, property_id),
    )
    if not updated:
        raise not_found("Акт не знайдено")


# --- Кімнати та типи кімнат -------------------------------------------------

@router.get("/rooms")
def rooms(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    rooms_ = db.fetch_all(
        """
        SELECT r.room_id, r.room_number, r.floor, r.capacity, r.is_available,
               r.room_type_id, t.name AS room_type_name
        FROM rooms r LEFT JOIN room_types t ON t.room_type_id = r.room_type_id
        WHERE r.property_id = %s
        ORDER BY r.floor NULLS LAST, r.room_number
        """,
        (property_id,),
    )
    places = db.fetch_all(
        """
        SELECT rp.room_id, rp.place_id, rp.place_number, rp.is_available,
               u.first_name || ' ' || u.last_name AS occupant, s.student_id,
               EXISTS (SELECT 1 FROM housing_applications a WHERE a.offered_place_id = rp.place_id
                       AND a.status IN ('offered', 'accepted', 'signed')) AS reserved
        FROM room_places rp
        JOIN rooms r ON r.room_id = rp.room_id
        LEFT JOIN students s ON s.place_id = rp.place_id
        LEFT JOIN users u ON u.user_id = s.user_id
        WHERE r.property_id = %s AND rp.place_number <= r.capacity
        ORDER BY rp.place_number
        """,
        (property_id,),
    )
    by_room: dict[int, list] = {}
    for place in places:
        by_room.setdefault(place.pop("room_id"), []).append(place)
    for room in rooms_:
        room["places"] = by_room.get(room["room_id"], [])
    return rooms_


class RoomIn(BaseModel):
    room_number: str = Field(min_length=1, max_length=10)
    floor: int | None = Field(default=None, ge=-3, le=60)
    capacity: int = Field(ge=1, le=4)
    room_type_id: int | None = None
    is_available: bool = True


def _check_room_type(property_id: int, room_type_id: int | None) -> None:
    if room_type_id is not None and not db.fetch_val(
        "SELECT 1 FROM room_types WHERE room_type_id = %s AND property_id = %s",
        (room_type_id, property_id),
    ):
        raise ValueError("Тип кімнати не належить цій резиденції")


def _sync_places(room_id: int, capacity: int) -> None:
    db.execute(
        """
        INSERT INTO room_places (room_id, place_number)
        SELECT %s, n FROM generate_series(1, %s) n
        ON CONFLICT (room_id, place_number) DO NOTHING
        """,
        (room_id, capacity),
    )


@router.post("/rooms", status_code=201)
def create_room(property_id: int, payload: RoomIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        _check_room_type(property_id, payload.room_type_id)
        if db.fetch_val(
            "SELECT 1 FROM rooms WHERE property_id = %s AND room_number = %s",
            (property_id, payload.room_number.strip()),
        ):
            raise conflict("Кімната з таким номером уже існує")
        room_id = db.fetch_val(
            """
            INSERT INTO rooms (property_id, room_number, floor, capacity, room_type_id, is_available)
            VALUES (%s, %s, %s, %s, %s, %s) RETURNING room_id
            """,
            (property_id, payload.room_number.strip(), payload.floor, payload.capacity,
             payload.room_type_id, payload.is_available),
        )
        _sync_places(room_id, payload.capacity)
        audit(user.user_id, property_id, "create", "room", room_id)
        return {"room_id": room_id}


@router.patch("/rooms/{room_id}", status_code=204)
def update_room(property_id: int, room_id: int, payload: RoomIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        room = db.fetch_one(
            "SELECT room_id FROM rooms WHERE room_id = %s AND property_id = %s FOR UPDATE",
            (room_id, property_id),
        )
        if room is None:
            raise not_found("Кімнату не знайдено")
        _check_room_type(property_id, payload.room_type_id)
        busy = db.fetch_val(
            """
            SELECT max(rp.place_number) FROM room_places rp
            WHERE rp.room_id = %s AND (
                EXISTS (SELECT 1 FROM students s WHERE s.place_id = rp.place_id)
                OR EXISTS (SELECT 1 FROM housing_applications a WHERE a.offered_place_id = rp.place_id
                           AND a.status IN ('offered', 'accepted', 'signed')))
            """,
            (room_id,),
        )
        if busy and payload.capacity < busy:
            raise conflict("Не можна зменшити місткість: місця зайняті або зарезервовані")
        db.execute(
            """
            UPDATE rooms SET room_number = %s, floor = %s, capacity = %s, room_type_id = %s,
                   is_available = %s
            WHERE room_id = %s
            """,
            (payload.room_number.strip(), payload.floor, payload.capacity, payload.room_type_id,
             payload.is_available, room_id),
        )
        _sync_places(room_id, payload.capacity)


class PlaceToggleIn(BaseModel):
    is_available: bool


@router.patch("/places/{place_id}", status_code=204)
def toggle_place(property_id: int, place_id: int, payload: PlaceToggleIn, user: CurrentUserDep):
    require_manage(user, property_id)
    updated = db.execute(
        """
        UPDATE room_places rp SET is_available = %s FROM rooms r
        WHERE rp.place_id = %s AND r.room_id = rp.room_id AND r.property_id = %s
        """,
        (payload.is_available, place_id, property_id),
    )
    if not updated:
        raise not_found("Місце не знайдено")


class RoomTypeIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: str = Field(pattern="^(shared|block|ensuite|studio|accessible)$")
    beds_per_room: int = Field(ge=1, le=4)
    area_m2: float | None = Field(default=None, gt=0, le=500)
    price_month: float = Field(ge=0, le=100000)
    description: str = Field(default="", max_length=3000)
    amenities: list[str] = Field(default_factory=list, max_length=30)
    is_active: bool = True
    media_ids: list[int] = Field(default_factory=list, max_length=12)


@router.get("/room-types")
def room_types(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    rows = db.fetch_all(
        """
        SELECT t.*, (SELECT count(*) FROM rooms r WHERE r.room_type_id = t.room_type_id)::int AS rooms
        FROM room_types t WHERE t.property_id = %s ORDER BY t.sort_order, t.price_month
        """,
        (property_id,),
    )
    photos = media_for("room_type", [row["room_type_id"] for row in rows])
    for row in rows:
        row["photos"] = photos.get(row["room_type_id"], [])
    return rows


@router.post("/room-types", status_code=201)
def create_room_type(property_id: int, payload: RoomTypeIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        room_type_id = db.fetch_val(
            """
            INSERT INTO room_types (property_id, name, kind, beds_per_room, area_m2, price_month,
                                    description, amenities, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING room_type_id
            """,
            (property_id, payload.name.strip(), payload.kind, payload.beds_per_room, payload.area_m2,
             payload.price_month, payload.description.strip(), payload.amenities, payload.is_active),
        )
        attach(payload.media_ids, "room_type", room_type_id, user.user_id)
        return {"room_type_id": room_type_id}


@router.patch("/room-types/{room_type_id}", status_code=204)
def update_room_type(property_id: int, room_type_id: int, payload: RoomTypeIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        updated = db.execute(
            """
            UPDATE room_types SET name = %s, kind = %s, beds_per_room = %s, area_m2 = %s,
                   price_month = %s, description = %s, amenities = %s, is_active = %s
            WHERE room_type_id = %s AND property_id = %s
            """,
            (payload.name.strip(), payload.kind, payload.beds_per_room, payload.area_m2,
             payload.price_month, payload.description.strip(), payload.amenities, payload.is_active,
             room_type_id, property_id),
        )
        if not updated:
            raise not_found("Тип кімнати не знайдено")
        attach(payload.media_ids, "room_type", room_type_id, user.user_id)


# --- Навчальні періоди --------------------------------------------------------

class PeriodIn(BaseModel):
    name: str = Field(min_length=3, max_length=50)
    starts_on: str
    ends_on: str
    applications_open: bool = True


def _organization(property_id: int) -> int:
    return db.fetch_val("SELECT organization_id FROM properties WHERE property_id = %s", (property_id,))


@router.get("/periods")
def periods(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    return db.fetch_all(
        "SELECT * FROM academic_periods WHERE organization_id = %s ORDER BY starts_on DESC",
        (_organization(property_id),),
    )


@router.post("/periods", status_code=201)
def create_period(property_id: int, payload: PeriodIn, user: CurrentUserDep):
    require_manage(user, property_id)
    return {
        "period_id": db.fetch_val(
            """
            INSERT INTO academic_periods (organization_id, name, starts_on, ends_on, applications_open)
            VALUES (%s, %s, %s, %s, %s) RETURNING period_id
            """,
            (_organization(property_id), payload.name.strip(), payload.starts_on, payload.ends_on,
             payload.applications_open),
        )
    }


@router.patch("/periods/{period_id}", status_code=204)
def update_period(property_id: int, period_id: int, payload: PeriodIn, user: CurrentUserDep):
    require_manage(user, property_id)
    updated = db.execute(
        """
        UPDATE academic_periods SET name = %s, starts_on = %s, ends_on = %s, applications_open = %s
        WHERE period_id = %s AND organization_id = %s
        """,
        (payload.name.strip(), payload.starts_on, payload.ends_on, payload.applications_open,
         period_id, _organization(property_id)),
    )
    if not updated:
        raise not_found("Період не знайдено")


# --- Налаштування резиденції ---------------------------------------------------

class PropertyIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=60)
    address: str = Field(min_length=3, max_length=150)
    description: str = Field(default="", max_length=5000)
    amenities: list[str] = Field(default_factory=list, max_length=40)
    nearby_universities: list[str] = Field(default_factory=list, max_length=20)
    rules: str = Field(default="", max_length=10000)
    check_in_info: str = Field(default="", max_length=5000)
    floors: int | None = Field(default=None, ge=1, le=60)
    contact_phone: str | None = Field(default=None, max_length=30)
    contact_email: str | None = Field(default=None, max_length=150)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    guest_hours_from: str = "08:00"
    guest_hours_to: str = "22:00"
    overnight_guest_limit: int = Field(default=3, ge=0, le=31)
    is_published: bool = False
    cover_media_id: int | None = None
    alert_region: str | None = Field(default=None, max_length=100)
    alert_region_uid: int | None = None


@router.get("/settings")
def property_settings(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    row = db.fetch_one(
        """
        SELECT p.*, m.storage_key AS cover_key, o.name AS organization_name
        FROM properties p
        JOIN organizations o ON o.organization_id = p.organization_id
        LEFT JOIN media m ON m.media_id = p.cover_media_id
        WHERE p.property_id = %s
        """,
        (property_id,),
    )
    row["cover_url"] = media_url(row.pop("cover_key"))
    row["photos"] = media_for("property", [property_id]).get(property_id, [])
    return row


@router.put("/settings", status_code=204)
def update_property_settings(property_id: int, payload: PropertyIn, user: CurrentUserDep):
    require_manage(user, property_id)
    data = payload.model_dump()
    with db.transaction():
        if data["cover_media_id"] is not None and not db.fetch_val(
            "SELECT 1 FROM media WHERE media_id = %s AND (owner_type IS NULL OR "
            "(owner_type = 'property' AND owner_id = %s))",
            (data["cover_media_id"], property_id),
        ):
            raise ValueError("Фото обкладинки не знайдено")
        db.execute(
            """
            UPDATE properties SET name = %(name)s, city = %(city)s, address = %(address)s,
                   description = %(description)s, amenities = %(amenities)s,
                   nearby_universities = %(nearby_universities)s, rules = %(rules)s,
                   check_in_info = %(check_in_info)s, floors = %(floors)s,
                   contact_phone = %(contact_phone)s, contact_email = %(contact_email)s,
                   lat = %(lat)s, lng = %(lng)s, guest_hours_from = %(guest_hours_from)s,
                   guest_hours_to = %(guest_hours_to)s,
                   overnight_guest_limit = %(overnight_guest_limit)s,
                   is_published = %(is_published)s, cover_media_id = %(cover_media_id)s,
                   alert_region = %(alert_region)s, alert_region_uid = %(alert_region_uid)s
            WHERE property_id = %(property_id)s
            """,
            {**data, "property_id": property_id},
        )
        audit(user.user_id, property_id, "update", "property", property_id)


class PhotoIn(BaseModel):
    media_id: int


@router.post("/photos", status_code=204)
def add_photo(property_id: int, payload: PhotoIn, user: CurrentUserDep):
    require_manage(user, property_id)
    attach([payload.media_id], "property", property_id, user.user_id)


@router.delete("/photos/{media_id}", status_code=204)
def remove_photo(property_id: int, media_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    db.execute(
        "UPDATE media SET owner_type = NULL, owner_id = NULL "
        "WHERE media_id = %s AND owner_type = 'property' AND owner_id = %s",
        (media_id, property_id),
    )


@router.post("/join-code")
def regenerate_join_code(property_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    code = "".join(secrets.choice(alphabet) for _ in range(8))
    db.execute("UPDATE properties SET join_code = %s WHERE property_id = %s", (code, property_id))
    audit(user.user_id, property_id, "regenerate", "join_code", property_id)
    return {"join_code": code}

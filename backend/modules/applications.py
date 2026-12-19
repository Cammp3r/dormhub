"""Шлях студента до поселення: заявка → пропозиція місця → договір → заселення.

Також «я вже живу тут»: приєднання до резиденції за кодом із підтвердженням
персоналом (для мешканців, яких поселили поза застосунком).
"""
import json
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import audit, media_url, notify, property_staff_ids
from backend.deps import CurrentUserDep, conflict, forbidden, not_found
from backend.modules.housing_common import BENEFIT_LABELS, BENEFIT_POINTS, expire_offers
from backend.modules.media import attach, media_for

router = APIRouter(prefix="/api", tags=["applications"])


class ApplicationIn(BaseModel):
    property_id: int
    period_id: int
    room_type_id: int | None = None
    benefits: list[str] = Field(default_factory=list, max_length=6)
    home_city: str = Field(default="", max_length=100)
    distance_km: int = Field(default=0, ge=0, le=20000)
    message: str = Field(default="", max_length=2000)
    document_media_ids: list[int] = Field(default_factory=list, max_length=10)


class SignIn(BaseModel):
    full_name: str = Field(min_length=3, max_length=120)
    agree: bool


class ClaimIn(BaseModel):
    join_code: str = Field(min_length=4, max_length=20)
    room_number: str = Field(min_length=1, max_length=10)
    note: str = Field(default="", max_length=500)


@router.get("/benefits")
def benefit_categories():
    return [
        {"code": code, "label": BENEFIT_LABELS[code], "points": points}
        for code, points in BENEFIT_POINTS.items()
    ]


@router.post("/applications", status_code=201)
def create_application(payload: ApplicationIn, user: CurrentUserDep):
    unknown = set(payload.benefits) - set(BENEFIT_POINTS)
    if unknown:
        raise ValueError("Невідома пільгова категорія")
    if payload.benefits and not payload.document_media_ids:
        raise ValueError("Додайте документ, що підтверджує пільгу")
    with db.transaction():
        prop = db.fetch_one(
            "SELECT property_id, organization_id, name FROM properties "
            "WHERE property_id = %s AND is_published",
            (payload.property_id,),
        )
        if prop is None:
            raise not_found("Резиденцію не знайдено")
        period = db.fetch_one(
            """
            SELECT period_id FROM academic_periods
            WHERE period_id = %s AND organization_id = %s AND applications_open
              AND ends_on > CURRENT_DATE
            """,
            (payload.period_id, prop["organization_id"]),
        )
        if period is None:
            raise ValueError("Подання заявок на цей період закрито")
        if payload.room_type_id is not None and not db.fetch_val(
            "SELECT 1 FROM room_types WHERE room_type_id = %s AND property_id = %s AND is_active",
            (payload.room_type_id, payload.property_id),
        ):
            raise ValueError("Тип кімнати не належить цій резиденції")
        if db.fetch_val(
            """
            SELECT 1 FROM housing_applications
            WHERE user_id = %s AND period_id = %s
              AND status IN ('submitted', 'offered', 'accepted', 'signed')
            """,
            (user.user_id, payload.period_id),
        ):
            raise conflict("У вас уже є активна заявка на цей період")
        application_id = db.fetch_val(
            """
            INSERT INTO housing_applications
                (user_id, property_id, room_type_id, period_id, benefits, home_city,
                 distance_km, message)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING application_id
            """,
            (user.user_id, payload.property_id, payload.room_type_id, payload.period_id,
             sorted(set(payload.benefits)), payload.home_city.strip(), payload.distance_km,
             payload.message.strip()),
        )
        attach(payload.document_media_ids, "application", application_id, user.user_id)
        notify(
            property_staff_ids(payload.property_id),
            "application",
            "Нова заявка на поселення",
            f"{user.full_name} подав(ла) заявку до «{prop['name']}».",
            "/staff/applications",
        )
        return {"application_id": application_id}


APPLICATION_SELECT = """
    SELECT a.application_id, a.status, a.benefits, a.benefits_verified, a.home_city,
           a.distance_km, a.message, a.offer_expires_at, a.rejection_reason,
           a.created_at, a.updated_at, a.property_id, a.period_id, a.room_type_id,
           p.name AS property_name, p.city, p.address, p.check_in_info,
           ap.name AS period_name, ap.starts_on, ap.ends_on,
           t.name AS room_type_name, t.price_month,
           r.room_number AS offered_room, r.floor AS offered_floor,
           rp.place_number AS offered_place, ot.name AS offered_room_type,
           ot.price_month AS offered_price,
           c.contract_id, c.status AS contract_status, c.number AS contract_number
    FROM housing_applications a
    JOIN properties p ON p.property_id = a.property_id
    JOIN academic_periods ap ON ap.period_id = a.period_id
    LEFT JOIN room_types t ON t.room_type_id = a.room_type_id
    LEFT JOIN room_places rp ON rp.place_id = a.offered_place_id
    LEFT JOIN rooms r ON r.room_id = rp.room_id
    LEFT JOIN room_types ot ON ot.room_type_id = r.room_type_id
    LEFT JOIN contracts c ON c.application_id = a.application_id
"""


@router.get("/applications/my")
def my_applications(user: CurrentUserDep):
    expire_offers()
    rows = db.fetch_all(
        APPLICATION_SELECT + " WHERE a.user_id = %s ORDER BY a.created_at DESC",
        (user.user_id,),
    )
    docs = media_for("application", [row["application_id"] for row in rows])
    for row in rows:
        row["documents"] = docs.get(row["application_id"], [])
    return rows


def _own_application(application_id: int, user_id: int) -> dict:
    row = db.fetch_one(
        "SELECT * FROM housing_applications WHERE application_id = %s FOR UPDATE",
        (application_id,),
    )
    if row is None or row["user_id"] != user_id:
        raise not_found("Заявку не знайдено")
    return row


@router.post("/applications/{application_id}/cancel", status_code=204)
def cancel_application(application_id: int, user: CurrentUserDep):
    with db.transaction():
        app = _own_application(application_id, user.user_id)
        if app["status"] not in ("submitted", "offered", "accepted"):
            raise conflict("Цю заявку вже не можна скасувати")
        db.execute(
            "UPDATE housing_applications SET status = 'cancelled', updated_at = now() "
            "WHERE application_id = %s",
            (application_id,),
        )
        db.execute(
            "UPDATE contracts SET status = 'terminated' WHERE application_id = %s "
            "AND status = 'pending_signature'",
            (application_id,),
        )


CONTRACT_TEMPLATE = """ДОГОВІР НАЙМУ ЖИТЛОВОГО ПРИМІЩЕННЯ № {number}

м. {city}                                                    {today}

{organization} (далі «Наймодавець») та {tenant} (далі «Наймач») уклали цей договір про таке.

1. ПРЕДМЕТ ДОГОВОРУ
1.1. Наймодавець надає Наймачеві у тимчасове користування ліжко-місце № {place} у кімнаті № {room} ({room_type}), поверх {floor}, у резиденції «{property}» за адресою: {address}.
1.2. Строк найму: з {starts_on} по {ends_on} ({period}).

2. ПЛАТА ЗА ПРОЖИВАННЯ
2.1. Плата за проживання становить {price} грн на місяць.
2.2. Порядок і строки оплати визначаються правилами Наймодавця. Пільги, на які має право Наймач, застосовуються відповідно до чинного законодавства та рішень Наймодавця.

3. ПРАВА ТА ОБОВ'ЯЗКИ НАЙМАЧА
3.1. Дотримуватися правил внутрішнього розпорядку резиденції, правил пожежної безпеки та порядку дій під час повітряної тривоги.
3.2. Бережливо ставитися до майна, повідомляти про несправності через застосунок.
3.3. Під час заселення заповнити акт стану кімнати та майна протягом 7 днів.
3.4. Реєструвати гостей у застосунку відповідно до встановлених годин відвідування.
3.5. У разі виселення звільнити місце, повернути ключі та майно в належному стані.

4. ОБОВ'ЯЗКИ НАЙМОДАВЦЯ
4.1. Забезпечити Наймача місцем проживання, меблями та доступом до спільних приміщень.
4.2. Розглядати звернення щодо ремонту в розумні строки.
4.3. Інформувати мешканців про найближче укриття та зміни в роботі інженерних систем.

5. ПРИКІНЦЕВІ ПОЛОЖЕННЯ
5.1. Договір набирає чинності з моменту підписання Наймачем в електронній формі.
5.2. Договір може бути розірвано за згодою сторін або з підстав, передбачених законодавством.

Правила резиденції:
{rules}
"""


def _generate_contract(app: dict) -> int:
    data = db.fetch_one(
        """
        SELECT p.name AS property, p.city, p.address, p.rules, o.name AS organization,
               r.room_number AS room, r.floor, rp.place_number AS place, rp.place_id,
               COALESCE(t.name, 'кімната') AS room_type, COALESCE(t.price_month, 0) AS price,
               ap.name AS period, ap.starts_on, ap.ends_on,
               u.first_name || ' ' || u.last_name AS tenant
        FROM housing_applications a
        JOIN properties p ON p.property_id = a.property_id
        JOIN organizations o ON o.organization_id = p.organization_id
        JOIN room_places rp ON rp.place_id = a.offered_place_id
        JOIN rooms r ON r.room_id = rp.room_id
        LEFT JOIN room_types t ON t.room_type_id = r.room_type_id
        JOIN academic_periods ap ON ap.period_id = a.period_id
        JOIN users u ON u.user_id = a.user_id
        WHERE a.application_id = %s
        """,
        (app["application_id"],),
    )
    starts_on = max(data["starts_on"], date.today())
    number = f"{date.today():%Y}-{app['property_id']:03d}-{app['application_id']:05d}"
    body = CONTRACT_TEMPLATE.format(
        number=number,
        today=f"{date.today():%d.%m.%Y}",
        starts_on=f"{starts_on:%d.%m.%Y}",
        ends_on=f"{data['ends_on']:%d.%m.%Y}",
        floor=data["floor"] if data["floor"] is not None else "—",
        price=f"{data['price']:.2f}",
        rules=data["rules"] or "Згідно з правилами внутрішнього розпорядку резиденції.",
        **{k: v for k, v in data.items() if k not in ("floor", "price", "rules", "starts_on", "ends_on")},
    )
    return db.fetch_val(
        """
        INSERT INTO contracts (application_id, user_id, property_id, place_id, number,
                               starts_on, ends_on, price_month, body)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (application_id) DO UPDATE
            SET body = EXCLUDED.body, status = 'pending_signature', place_id = EXCLUDED.place_id
        RETURNING contract_id
        """,
        (app["application_id"], app["user_id"], app["property_id"], data["place_id"], number,
         starts_on, data["ends_on"], data["price"], body),
    )


@router.post("/applications/{application_id}/accept")
def accept_offer(application_id: int, user: CurrentUserDep):
    expire_offers()
    with db.transaction():
        app = _own_application(application_id, user.user_id)
        if app["status"] != "offered":
            raise conflict("Пропозиція вже неактуальна")
        db.execute(
            "UPDATE housing_applications SET status = 'accepted', updated_at = now() "
            "WHERE application_id = %s",
            (application_id,),
        )
        contract_id = _generate_contract(app)
        return {"contract_id": contract_id}


@router.post("/applications/{application_id}/decline", status_code=204)
def decline_offer(application_id: int, user: CurrentUserDep):
    with db.transaction():
        app = _own_application(application_id, user.user_id)
        if app["status"] != "offered":
            raise conflict("Пропозиція вже неактуальна")
        db.execute(
            "UPDATE housing_applications SET status = 'declined', updated_at = now() "
            "WHERE application_id = %s",
            (application_id,),
        )
        notify(
            property_staff_ids(app["property_id"]),
            "application",
            "Пропозицію відхилено",
            f"{user.full_name} відмовився(лась) від запропонованого місця.",
            "/staff/applications",
        )


def _contract_for(contract_id: int, user) -> dict:
    row = db.fetch_one(
        """
        SELECT c.*, u.first_name || ' ' || u.last_name AS tenant_name, p.name AS property_name
        FROM contracts c
        JOIN users u ON u.user_id = c.user_id
        JOIN properties p ON p.property_id = c.property_id
        WHERE c.contract_id = %s
        """,
        (contract_id,),
    )
    if row is None or (row["user_id"] != user.user_id and not user.can_manage(row["property_id"])):
        raise not_found("Договір не знайдено")
    row.pop("signature_ip", None)
    return row


@router.get("/contracts/{contract_id}")
def get_contract(contract_id: int, user: CurrentUserDep):
    return _contract_for(contract_id, user)


@router.post("/contracts/{contract_id}/sign")
def sign_contract(contract_id: int, payload: SignIn, user: CurrentUserDep):
    if not payload.agree:
        raise ValueError("Підтвердіть згоду з умовами договору")
    with db.transaction():
        contract = db.fetch_one(
            "SELECT * FROM contracts WHERE contract_id = %s FOR UPDATE", (contract_id,)
        )
        if contract is None or contract["user_id"] != user.user_id:
            raise not_found("Договір не знайдено")
        if contract["status"] != "pending_signature":
            raise conflict("Договір уже підписано або розірвано")
        typed = " ".join(payload.full_name.split()).lower()
        if typed != user.full_name.lower():
            raise ValueError("Введіть ім'я та прізвище точно як у профілі")
        app = db.fetch_one(
            "SELECT status, property_id FROM housing_applications WHERE application_id = %s FOR UPDATE",
            (contract["application_id"],),
        )
        if app["status"] != "accepted":
            raise conflict("Заявка вже неактуальна")
        db.execute(
            "UPDATE contracts SET status = 'signed', signed_at = now(), signed_name = %s "
            "WHERE contract_id = %s",
            (user.full_name, contract_id),
        )
        db.execute(
            "UPDATE housing_applications SET status = 'signed', updated_at = now() "
            "WHERE application_id = %s",
            (contract["application_id"],),
        )
        notify(
            property_staff_ids(contract["property_id"]),
            "application",
            "Договір підписано",
            f"{user.full_name} підписав(ла) договір № {contract['number']}. Можна заселяти.",
            "/staff/applications",
        )
        return _contract_for(contract_id, user)


# --- «Я вже живу тут»: приєднання за кодом резиденції ---------------------

@router.get("/join/{code}")
def join_info(code: str, user: CurrentUserDep):
    prop = db.fetch_one(
        "SELECT property_id, name, city, address FROM properties WHERE join_code = %s",
        (code.strip().upper(),),
    )
    if prop is None:
        raise not_found("Код не знайдено. Перевірте його в адміністрації гуртожитку.")
    return prop


@router.post("/claims", status_code=201)
def create_claim(payload: ClaimIn, user: CurrentUserDep):
    if user.residency is not None:
        raise conflict("Ви вже підтверджений мешканець")
    with db.transaction():
        prop = db.fetch_one(
            "SELECT property_id, name FROM properties WHERE join_code = %s",
            (payload.join_code.strip().upper(),),
        )
        if prop is None:
            raise not_found("Код не знайдено")
        room_number = payload.room_number.strip()
        if not db.fetch_val(
            "SELECT 1 FROM rooms WHERE property_id = %s AND room_number = %s",
            (prop["property_id"], room_number),
        ):
            raise ValueError("Кімнату з таким номером не знайдено в цій резиденції")
        if db.fetch_val(
            "SELECT 1 FROM residency_claims WHERE user_id = %s AND status = 'pending'", (user.user_id,)
        ):
            raise conflict("У вас уже є запит на підтвердження")
        claim_id = db.fetch_val(
            """
            INSERT INTO residency_claims (user_id, property_id, room_number, note)
            VALUES (%s, %s, %s, %s) RETURNING claim_id
            """,
            (user.user_id, prop["property_id"], room_number, payload.note.strip()),
        )
        notify(
            property_staff_ids(prop["property_id"]),
            "claim",
            "Запит на підтвердження проживання",
            f"{user.full_name}, кімната {room_number}",
            "/staff/residents?tab=claims",
        )
        return {"claim_id": claim_id}


@router.get("/claims/my")
def my_claims(user: CurrentUserDep):
    return db.fetch_all(
        """
        SELECT c.claim_id, c.room_number, c.status, c.rejection_reason, c.created_at,
               p.name AS property_name
        FROM residency_claims c JOIN properties p ON p.property_id = c.property_id
        WHERE c.user_id = %s ORDER BY c.created_at DESC
        """,
        (user.user_id,),
    )


@router.post("/claims/{claim_id}/cancel", status_code=204)
def cancel_claim(claim_id: int, user: CurrentUserDep):
    updated = db.execute(
        "UPDATE residency_claims SET status = 'cancelled' "
        "WHERE claim_id = %s AND user_id = %s AND status = 'pending'",
        (claim_id, user.user_id),
    )
    if not updated:
        raise not_found("Активний запит не знайдено")


# --- Моє проживання ---------------------------------------------------------

CONDITION_ITEMS = [
    "Ліжко та матрац", "Шафа", "Стіл і стілець", "Вікна", "Двері та замок",
    "Освітлення та розетки", "Сантехніка", "Стіни та підлога", "Опалення",
]


class ConditionItem(BaseModel):
    item: str = Field(min_length=1, max_length=100)
    state: str = Field(pattern="^(ok|issue)$")
    note: str = Field(default="", max_length=500)


class ConditionReportIn(BaseModel):
    items: list[ConditionItem] = Field(min_length=1, max_length=30)
    notes: str = Field(default="", max_length=2000)
    media_ids: list[int] = Field(default_factory=list, max_length=12)


@router.get("/tenancy")
def my_tenancy(user: CurrentUserDep):
    if user.residency is None:
        return None
    res = user.residency
    info = db.fetch_one(
        """
        SELECT h.residency_id, h.started_at, h.contract_id, p.name AS property_name,
               p.address, p.city, p.rules, p.check_in_info, p.contact_phone, p.contact_email,
               p.guest_hours_from, p.guest_hours_to, p.overnight_guest_limit,
               t.name AS room_type, t.price_month, c.number AS contract_number,
               c.ends_on AS contract_ends_on
        FROM residencies h
        JOIN rooms r ON r.room_id = h.room_id
        JOIN properties p ON p.property_id = r.property_id
        LEFT JOIN room_types t ON t.room_type_id = r.room_type_id
        LEFT JOIN contracts c ON c.contract_id = h.contract_id
        WHERE h.residency_id = %s
        """,
        (res.residency_id,),
    ) or {}
    roommates = db.fetch_all(
        """
        SELECT u.first_name, left(u.last_name, 1) || '.' AS last_initial,
               rp.place_number, m.storage_key AS avatar_key
        FROM students s
        JOIN users u ON u.user_id = s.user_id
        JOIN room_places rp ON rp.place_id = s.place_id
        LEFT JOIN media m ON m.media_id = u.avatar_media_id
        WHERE s.room_id = %s AND s.user_id <> %s
        ORDER BY rp.place_number
        """,
        (res.room_id, user.user_id),
    )
    for mate in roommates:
        mate["avatar_url"] = media_url(mate.pop("avatar_key"))
    report = db.fetch_one(
        "SELECT report_id, items, notes, submitted_at, reviewed_at FROM condition_reports "
        "WHERE residency_id = %s AND kind = 'move_in'",
        (res.residency_id,),
    )
    if report:
        report["photos"] = media_for("condition_report", [report["report_id"]]).get(report["report_id"], [])
    return {
        **res.__dict__,
        **info,
        "roommates": roommates,
        "condition_report": report,
        "condition_items": CONDITION_ITEMS,
    }


@router.post("/tenancy/condition-report", status_code=201)
def submit_condition_report(payload: ConditionReportIn, user: CurrentUserDep):
    if user.residency is None or user.residency.residency_id is None:
        raise forbidden("Акт стану доступний після заселення")
    with db.transaction():
        if db.fetch_val(
            "SELECT 1 FROM condition_reports WHERE residency_id = %s AND kind = 'move_in'",
            (user.residency.residency_id,),
        ):
            raise conflict("Акт уже подано")
        report_id = db.fetch_val(
            """
            INSERT INTO condition_reports (residency_id, kind, items, notes, submitted_by)
            VALUES (%s, 'move_in', %s::jsonb, %s, %s) RETURNING report_id
            """,
            (user.residency.residency_id,
             json.dumps([item.model_dump() for item in payload.items], ensure_ascii=False),
             payload.notes.strip(), user.user_id),
        )
        attach(payload.media_ids, "condition_report", report_id, user.user_id)
        issues = sum(1 for item in payload.items if item.state == "issue")
        notify(
            property_staff_ids(user.residency.property_id),
            "tenancy",
            "Подано акт стану кімнати",
            f"Кімната {user.residency.room_number}: зауважень — {issues}",
            "/staff/residents?tab=reports",
        )
        audit(user.user_id, user.residency.property_id, "submit", "condition_report", report_id)
        return {"report_id": report_id}

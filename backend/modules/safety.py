"""Безпека: статус будинку (світло, вода, опалення), повітряна тривога,
укриття та екстрені контакти.

Статус тривоги береться з alerts.in.ua, якщо задано ALERTS_API_TOKEN і для
резиденції вказано alert_region_uid; інакше використовується ручна позначка,
яку виставляє комендант.
"""
import json
import logging
import threading
import time
import urllib.request

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import audit, notify, property_resident_ids
from backend.config import settings
from backend.deps import CurrentUserDep, member_property_id, not_found, require_manage

router = APIRouter(prefix="/api", tags=["safety"])
logger = logging.getLogger("gurtom.safety")

_alert_cache: dict[int, tuple[float, bool | None]] = {}
_alert_lock = threading.Lock()
ALERT_CACHE_SECONDS = 30


def _api_alert(region_uid: int) -> bool | None:
    """True/False зі зовнішнього API або None, якщо дані недоступні."""
    with _alert_lock:
        cached = _alert_cache.get(region_uid)
        if cached and time.monotonic() - cached[0] < ALERT_CACHE_SECONDS:
            return cached[1]
    value = None
    try:
        request = urllib.request.Request(
            f"https://api.alerts.in.ua/v1/iot/active_air_raid_alerts/{region_uid}.json",
            headers={"Authorization": f"Bearer {settings.alerts_api_token}"},
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            status = json.loads(response.read().decode("utf-8"))
        # "A" - тривога в усій області, "P" - часткова, "N" - немає.
        value = status in ("A", "P")
    except (OSError, ValueError):
        logger.warning("alerts.in.ua недоступний для регіону %s", region_uid)
    with _alert_lock:
        _alert_cache[region_uid] = (time.monotonic(), value)
    return value


def alert_status(property_id: int) -> dict:
    row = db.fetch_one(
        """
        SELECT p.alert_region, p.alert_region_uid, b.alert_active, b.updated_at
        FROM properties p LEFT JOIN building_status b ON b.property_id = p.property_id
        WHERE p.property_id = %s
        """,
        (property_id,),
    )
    if settings.alerts_api_token and row and row["alert_region_uid"]:
        live = _api_alert(row["alert_region_uid"])
        if live is not None:
            return {"active": live, "source": "alerts.in.ua", "region": row["alert_region"]}
    return {
        "active": bool(row and row["alert_active"]),
        "source": "manual",
        "region": row["alert_region"] if row else None,
        "updated_at": row["updated_at"] if row else None,
    }


def building_status(property_id: int) -> dict:
    status = db.fetch_one(
        """
        SELECT b.power, b.water, b.heating, b.internet, b.alert_active, b.note, b.updated_at,
               u.first_name || ' ' || u.last_name AS updated_by_name
        FROM building_status b LEFT JOIN users u ON u.user_id = b.updated_by
        WHERE b.property_id = %s
        """,
        (property_id,),
    )
    if status is None:
        db.execute("INSERT INTO building_status (property_id) VALUES (%s) ON CONFLICT DO NOTHING",
                   (property_id,))
        return building_status(property_id)
    return status


@router.get("/safety")
def safety(user: CurrentUserDep, property_id: int | None = None):
    pid = member_property_id(user, property_id)
    return {
        "building": building_status(pid),
        "alert": alert_status(pid),
        "shelters": db.fetch_all(
            """
            SELECT shelter_id, name, address, description, capacity, walk_minutes, has_power,
                   has_water, has_internet, is_accessible, lat, lng
            FROM shelters WHERE property_id = %s ORDER BY walk_minutes NULLS LAST, name
            """,
            (pid,),
        ),
        "contacts": db.fetch_all(
            """
            SELECT contact_id, kind, title, phone, description, property_id
            FROM emergency_contacts
            WHERE property_id IS NULL OR property_id = %s
            ORDER BY kind = 'staff' DESC, sort_order, title
            """,
            (pid,),
        ),
    }


class BuildingStatusIn(BaseModel):
    power: str = Field(pattern="^(on|off|generator)$")
    water: str = Field(pattern="^(ok|limited|off)$")
    heating: str = Field(pattern="^(ok|limited|off)$")
    internet: str = Field(pattern="^(ok|limited|off)$")
    alert_active: bool = False
    note: str = Field(default="", max_length=500)
    notify_residents: bool = True


LABELS = {
    "power": {"on": "світло є", "off": "світла немає", "generator": "працює генератор"},
    "water": {"ok": "вода є", "limited": "вода з перебоями", "off": "води немає"},
    "heating": {"ok": "опалення працює", "limited": "опалення слабке", "off": "опалення вимкнено"},
    "internet": {"ok": "інтернет працює", "limited": "інтернет з перебоями", "off": "інтернету немає"},
}


@router.put("/staff/{property_id}/building-status", status_code=204)
def update_building_status(property_id: int, payload: BuildingStatusIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        before = building_status(property_id)
        db.execute(
            """
            UPDATE building_status
            SET power = %s, water = %s, heating = %s, internet = %s, alert_active = %s, note = %s,
                updated_by = %s, updated_at = now()
            WHERE property_id = %s
            """,
            (payload.power, payload.water, payload.heating, payload.internet, payload.alert_active,
             payload.note.strip(), user.user_id, property_id),
        )
        changes = [LABELS[key][getattr(payload, key)] for key in LABELS
                   if getattr(payload, key) != before[key]]
        if payload.alert_active != before["alert_active"]:
            changes.insert(0, "ПОВІТРЯНА ТРИВОГА - пройдіть в укриття" if payload.alert_active
                           else "Відбій тривоги")
        if changes and payload.notify_residents:
            notify(property_resident_ids(property_id), "safety", "Стан будинку змінився",
                   "; ".join(changes) + (f". {payload.note.strip()}" if payload.note.strip() else ""),
                   "/safety")
        audit(user.user_id, property_id, "update", "building_status", property_id, changes=changes)


class ShelterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    address: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=1000)
    capacity: int | None = Field(default=None, ge=1, le=100000)
    walk_minutes: int | None = Field(default=None, ge=0, le=120)
    has_power: bool = False
    has_water: bool = False
    has_internet: bool = False
    is_accessible: bool = False
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


SHELTER_COLUMNS = ("name", "address", "description", "capacity", "walk_minutes", "has_power",
                   "has_water", "has_internet", "is_accessible", "lat", "lng")


@router.post("/staff/{property_id}/shelters", status_code=201)
def create_shelter(property_id: int, payload: ShelterIn, user: CurrentUserDep):
    require_manage(user, property_id)
    data = payload.model_dump()
    return {
        "shelter_id": db.fetch_val(
            f"INSERT INTO shelters (property_id, {', '.join(SHELTER_COLUMNS)}) "
            f"VALUES (%s, {', '.join(['%s'] * len(SHELTER_COLUMNS))}) RETURNING shelter_id",
            (property_id, *[data[c] for c in SHELTER_COLUMNS]),
        )
    }


@router.put("/staff/{property_id}/shelters/{shelter_id}", status_code=204)
def update_shelter(property_id: int, shelter_id: int, payload: ShelterIn, user: CurrentUserDep):
    require_manage(user, property_id)
    data = payload.model_dump()
    updated = db.execute(
        f"UPDATE shelters SET {', '.join(f'{c} = %s' for c in SHELTER_COLUMNS)} "
        "WHERE shelter_id = %s AND property_id = %s",
        (*[data[c] for c in SHELTER_COLUMNS], shelter_id, property_id),
    )
    if not updated:
        raise not_found("Укриття не знайдено")


@router.delete("/staff/{property_id}/shelters/{shelter_id}", status_code=204)
def delete_shelter(property_id: int, shelter_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    if not db.execute("DELETE FROM shelters WHERE shelter_id = %s AND property_id = %s",
                      (shelter_id, property_id)):
        raise not_found("Укриття не знайдено")


class ContactIn(BaseModel):
    kind: str = Field(pattern="^(emergency|support|staff)$")
    title: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=2, max_length=40)
    description: str = Field(default="", max_length=300)


@router.post("/staff/{property_id}/contacts", status_code=201)
def create_contact(property_id: int, payload: ContactIn, user: CurrentUserDep):
    require_manage(user, property_id)
    return {
        "contact_id": db.fetch_val(
            "INSERT INTO emergency_contacts (property_id, kind, title, phone, description) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING contact_id",
            (property_id, payload.kind, payload.title.strip(), payload.phone.strip(),
             payload.description.strip()),
        )
    }


@router.delete("/staff/{property_id}/contacts/{contact_id}", status_code=204)
def delete_contact(property_id: int, contact_id: int, user: CurrentUserDep):
    require_manage(user, property_id)
    if not db.execute("DELETE FROM emergency_contacts WHERE contact_id = %s AND property_id = %s",
                      (contact_id, property_id)):
        raise not_found("Контакт не знайдено")

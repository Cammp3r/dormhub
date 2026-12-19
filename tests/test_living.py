"""Сервіси проживання та спільнота: звернення, посилки, приміщення, гості,
оголошення, чати, події, безпека."""
from datetime import datetime, timedelta

from conftest import settle_new_resident

from backend import database as db
from backend.common import KYIV, now_kyiv


def test_maintenance_lifecycle(client, resident, staff, technician, property_id):
    response = resident.post("/api/maintenance", {
        "category": "Сантехніка", "description": "Тече бачок унітаза", "priority": "high",
        "permission_to_enter": True})
    assert response.status_code == 201
    request_id = response.json()["request_id"]
    tech_id = technician.get("/api/me").json()["user"]["user_id"]

    base = f"/api/staff/{property_id}/maintenance/{request_id}/update"
    # Технік не може змінювати чуже звернення.
    assert technician.post(base, {"state": "in_progress"}).status_code == 403
    assert staff.post(base, {"assigned_to": tech_id, "comment": "Прийде завтра"}).status_code == 204
    assert technician.post(base, {"state": "closed"}).status_code in (403, 409)
    assert technician.post(base, {"state": "in_progress"}).status_code == 204
    assert technician.post(base, {"state": "resolved", "comment": "Замінено клапан"}).status_code == 204

    assert resident.post(f"/api/maintenance/{request_id}/rate", {"rating": 5}).status_code == 204
    mine = next(r for r in resident.get("/api/maintenance").json() if r["request_id"] == request_id)
    assert mine["state"] == "closed" and mine["rating"] == 5
    assert [h["state"] for h in mine["history"]] == ["new", "assigned", "in_progress", "resolved", "closed"]
    # Закрите звернення не змінюється.
    assert staff.post(base, {"state": "in_progress"}).status_code == 409


def test_parcel_handover_requires_code(resident, staff, property_id):
    olena_id = resident.get("/api/me").json()["user"]["user_id"]
    response = staff.post(f"/api/staff/{property_id}/parcels",
                          {"recipient_id": olena_id, "carrier": "nova_poshta", "tracking_number": "20450000000001"})
    assert response.status_code == 201
    parcel_id = response.json()["parcel_id"]
    parcel = next(p for p in resident.get("/api/parcels").json() if p["parcel_id"] == parcel_id)
    wrong = "0000" if parcel["pickup_code"] != "0000" else "1111"
    url = f"/api/staff/{property_id}/parcels/{parcel_id}/handover"
    assert staff.post(url, {"code": wrong}).status_code == 422
    assert staff.post(url, {"code": parcel["pickup_code"]}).status_code == 204
    assert staff.post(url, {"code": parcel["pickup_code"]}).status_code == 404


def _free_slot(api, facility_id, min_hours_ahead=2):
    for offset in range(1, 4):
        day = (now_kyiv() + timedelta(days=offset)).date().isoformat()
        for slot in api.get(f"/api/facilities/{facility_id}/slots", params={"day": day}).json()["slots"]:
            if slot["state"] == "free":
                return slot["starts_at"]
    raise AssertionError("Немає вільних слотів")


def test_facility_booking_conflicts_and_limit(client, resident, staff, property_id):
    facility = next(f for f in resident.get("/api/facilities").json() if f["kind"] == "study_room")
    fid = facility["facility_id"]
    slot = _free_slot(resident, fid)
    assert resident.post(f"/api/facilities/{fid}/bookings", {"starts_at": slot}).status_code == 201

    neighbour = settle_new_resident(client, staff, property_id, first="Сусід")
    assert neighbour.post(f"/api/facilities/{fid}/bookings", {"starts_at": slot}).status_code == 409
    # Слот не з розкладу відхиляється.
    odd = (datetime.fromisoformat(slot) + timedelta(minutes=7)).isoformat()
    assert neighbour.post(f"/api/facilities/{fid}/bookings", {"starts_at": odd}).status_code == 422

    limit = facility["max_active_per_user"]
    for _ in range(limit):
        assert neighbour.post(f"/api/facilities/{fid}/bookings",
                              {"starts_at": _free_slot(neighbour, fid)}).status_code == 201
    # Понад ліміт активних бронювань - відмова.
    assert neighbour.post(f"/api/facilities/{fid}/bookings",
                          {"starts_at": _free_slot(neighbour, fid)}).status_code == 409


def test_guest_rules(client, staff, property_id):
    host = settle_new_resident(client, staff, property_id, first="Гостинний")
    tomorrow = (now_kyiv() + timedelta(days=1)).date()
    late = datetime.combine(tomorrow, datetime.min.time(), tzinfo=KYIV).replace(hour=21)
    response = host.post("/api/guests", {"guest_name": "Петро Іваненко",
                                         "starts_at": late.isoformat(),
                                         "ends_at": (late + timedelta(hours=3)).isoformat()})
    assert response.status_code == 422  # денний візит після 22:00

    limit = db.fetch_val("SELECT overnight_guest_limit FROM properties WHERE property_id = %s", (property_id,))
    for i in range(limit):
        start = late + timedelta(days=i)
        response = host.post("/api/guests", {"guest_name": "Брат Іваненко", "overnight": True,
                                             "starts_at": start.isoformat(),
                                             "ends_at": (start + timedelta(hours=12)).isoformat()})
        if start.month != late.month:
            break
        assert response.status_code == 201 and response.json()["status"] == "pending"
    else:
        response = host.post("/api/guests", {"guest_name": "Ще один гість", "overnight": True,
                                             "starts_at": late.isoformat(),
                                             "ends_at": (late + timedelta(hours=12)).isoformat()})
        assert response.status_code == 409

    pending = staff.get(f"/api/staff/{property_id}/guests", params={"pending": True}).json()
    visit = next(v for v in pending if v["guest_name"] == "Брат Іваненко")
    assert staff.post(f"/api/staff/{property_id}/guests/{visit['visit_id']}",
                      {"action": "approve"}).status_code == 204
    assert staff.post(f"/api/staff/{property_id}/guests/{visit['visit_id']}",
                      {"action": "approve"}).status_code == 409


def test_announcement_acknowledgement(client, resident, staff, property_id):
    response = staff.post(f"/api/staff/{property_id}/announcements", {
        "title": "Евакуаційні навчання", "body": "У п'ятницю о 12:00", "priority": "important",
        "requires_ack": True})
    announcement_id = response.json()["announcement_id"]
    home = resident.get("/api/home").json()
    assert any(a["announcement_id"] == announcement_id for a in home["announcements"])
    assert resident.post(f"/api/announcements/{announcement_id}/ack").status_code == 204
    stats = next(a for a in staff.get("/api/announcements", params={"property_id": property_id}).json()
                 if a["announcement_id"] == announcement_id)["stats"]
    assert stats["acks"] == 1 and stats["audience"] > 100
    pending = staff.get(f"/api/staff/{property_id}/announcements/{announcement_id}/pending").json()
    assert len(pending) == stats["audience"] - 1


def test_floor_announcement_hidden_from_other_floors(client, resident, staff, property_id):
    floor = resident.get("/api/me").json()["residency"]["floor"]
    other_floor = 1 if floor != 1 else 2
    response = staff.post(f"/api/staff/{property_id}/announcements", {
        "title": "Лише для поверху", "body": "Тест", "floor": other_floor})
    announcement_id = response.json()["announcement_id"]
    ids = [a["announcement_id"] for a in resident.get("/api/announcements").json()]
    assert announcement_id not in ids
    assert resident.post(f"/api/announcements/{announcement_id}/read").status_code == 404


def test_chat_access_and_moderation(client, resident, staff, property_id, other_property_id):
    channels = resident.get("/api/chat/channels").json()
    kinds = {c["kind"] for c in channels}
    assert kinds == {"property", "floor"}
    channel_id = next(c["channel_id"] for c in channels if c["kind"] == "property")

    sent = resident.post(f"/api/chat/channels/{channel_id}/messages", {"body": "Привіт усім!"})
    assert sent.status_code == 201
    message_id = sent.json()["message_id"]

    # Канал іншої резиденції недоступний.
    foreign = db.fetch_val("INSERT INTO channels (property_id, kind, name) VALUES (%s, 'property', 'X') "
                           "ON CONFLICT DO NOTHING RETURNING channel_id", (other_property_id,)) or \
        db.fetch_val("SELECT channel_id FROM channels WHERE property_id = %s AND kind = 'property'",
                     (other_property_id,))
    assert resident.get(f"/api/chat/channels/{foreign}/messages").status_code == 403

    neighbour = settle_new_resident(client, staff, property_id, first="Скаржник")
    assert neighbour.post(f"/api/chat/messages/{message_id}/report", {"reason": "Спам"}).status_code == 204
    assert neighbour.delete(f"/api/chat/messages/{message_id}").status_code == 403
    report = next(r for r in staff.get(f"/api/staff/{property_id}/reports").json()
                  if r["message_id"] == message_id)
    assert staff.post(f"/api/staff/{property_id}/reports/{report['report_id']}/resolve",
                      {"delete_message": True}).status_code == 204
    messages = resident.get(f"/api/chat/channels/{channel_id}/messages").json()
    deleted = next(m for m in messages if m["message_id"] == message_id)
    assert deleted["deleted_at"] is not None and deleted["body"] == ""


def test_chat_websocket_receives_messages(client, resident):
    channel_id = next(c["channel_id"] for c in resident.get("/api/chat/channels").json()
                      if c["kind"] == "floor")
    token = resident.headers["Authorization"].split()[1]
    with client.websocket_connect(f"/api/chat/ws?token={token}") as ws:
        ws.send_text("ping")
        assert ws.receive_json()["type"] == "pong"
        resident.post(f"/api/chat/channels/{channel_id}/messages", {"body": "Живе повідомлення"})
        event = ws.receive_json()
        assert event["type"] == "message" and event["message"]["body"] == "Живе повідомлення"


def test_event_capacity(client, staff, property_id):
    starts = (now_kyiv() + timedelta(days=3)).isoformat()
    event_id = staff.post(f"/api/staff/{property_id}/events", {
        "title": "Майстер-клас", "starts_at": starts, "capacity": 1}).json()["event_id"]
    first = settle_new_resident(client, staff, property_id, first="Перший")
    second = settle_new_resident(client, staff, property_id, first="Другий")
    assert first.post(f"/api/events/{event_id}/rsvp").status_code == 204
    assert second.post(f"/api/events/{event_id}/rsvp").status_code == 409
    assert first.delete(f"/api/events/{event_id}/rsvp").status_code == 204
    assert second.post(f"/api/events/{event_id}/rsvp").status_code == 204


def test_building_status_notifies_residents(resident, staff, property_id):
    before = resident.get("/api/me/notifications").json()["unread"]
    payload = {"power": "off", "water": "ok", "heating": "ok", "internet": "limited",
               "alert_active": True, "note": "Тривога, всі в укриття"}
    assert staff.put(f"/api/staff/{property_id}/building-status", payload).status_code == 204
    safety = resident.get("/api/safety").json()
    assert safety["alert"]["active"] is True and safety["building"]["power"] == "off"
    assert any(c["phone"] == "112" for c in safety["contacts"])
    assert resident.get("/api/me/notifications").json()["unread"] == before + 1
    staff.put(f"/api/staff/{property_id}/building-status", {**payload, "power": "on", "alert_active": False,
                                                           "internet": "ok", "notify_residents": False})


def test_staff_dashboard(staff, property_id):
    data = staff.get(f"/api/staff/{property_id}/dashboard").json()
    assert data["occupancy"]["beds"] >= data["occupancy"]["occupied"] > 0
    assert data["by_floor"] and "maintenance_quality" in data


def test_market(resident):
    response = resident.post("/api/market", {"kind": "sell", "title": "Продам мікрохвильовку", "price": 900})
    assert response.status_code == 201
    item_id = response.json()["item_id"]
    assert any(i["item_id"] == item_id and i["is_mine"] for i in resident.get("/api/market").json())
    assert resident.post("/api/market", {"kind": "give", "title": "Віддам стілець", "price": 10}).status_code == 422
    assert resident.post(f"/api/market/{item_id}/close").status_code == 204

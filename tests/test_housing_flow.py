"""Шлях до поселення: заявка з пільгою → пропозиція → договір → заселення → виселення."""
from concurrent.futures import ThreadPoolExecutor

from conftest import PNG, register, settle_new_resident

from backend import database as db


def _period(property_id):
    return db.fetch_val(
        """
        SELECT ap.period_id FROM academic_periods ap JOIN properties p
          ON p.organization_id = ap.organization_id
        WHERE p.property_id = %s AND ap.applications_open ORDER BY ap.starts_on DESC LIMIT 1
        """,
        (property_id,),
    )


def _apply(api, property_id, benefits=(), docs=()):
    response = api.post("/api/applications", {
        "property_id": property_id, "period_id": _period(property_id), "benefits": list(benefits),
        "home_city": "Херсон", "distance_km": 550, "document_media_ids": list(docs),
    })
    assert response.status_code == 201, response.text
    return response.json()["application_id"]


def _upload(api):
    response = api.client.post("/api/media", headers=api.headers,
                               files={"file": ("idp.png", PNG, "image/png")})
    assert response.status_code == 201, response.text
    return response.json()


def test_catalog_is_public(client, property_id):
    items = client.get("/api/catalog/properties").json()
    assert {item["property_id"] for item in items} >= {property_id}
    detail = client.get(f"/api/catalog/properties/{property_id}").json()
    assert detail["room_types"] and detail["shelters"] and detail["periods"]
    assert client.get("/api/catalog/properties", params={"city": "Львів"}).json()[0]["city"] == "Львів"


def test_full_application_flow(client, staff, property_id):
    student = register(client, first="Марко")

    # Пільга без документа не приймається.
    response = student.post("/api/applications", {
        "property_id": property_id, "period_id": _period(property_id), "benefits": ["idp"]})
    assert response.status_code == 422

    doc = _upload(student)
    application_id = _apply(student, property_id, ["idp"], [doc["media_id"]])
    # Друга активна заявка на той самий період заборонена.
    response = student.post("/api/applications", {"property_id": property_id, "period_id": _period(property_id)})
    assert response.status_code == 409

    # Документ пільги приватний: сторонній його не бачить, персонал - бачить.
    key = doc["url"].rsplit("/", 1)[1]
    assert client.get(f"/api/media/{key}").status_code == 404
    assert staff.get(f"/api/media/{key}").status_code == 200

    queue = staff.get(f"/api/staff/{property_id}/applications", params={"status": "submitted"}).json()
    mine = next(a for a in queue if a["application_id"] == application_id)
    assert mine["priority_score"] > 0 and mine["queue_position"] >= 1 and mine["documents"]

    places = staff.get(f"/api/staff/{property_id}/applications/{application_id}/free-places").json()
    place_id = places[0]["place_id"]
    assert staff.post(f"/api/staff/{property_id}/applications/{application_id}/offer",
                      {"place_id": place_id}).status_code == 204

    # Заселити до підписання договору не можна.
    assert staff.post(f"/api/staff/{property_id}/applications/{application_id}/check-in").status_code == 409

    contract_id = student.post(f"/api/applications/{application_id}/accept").json()["contract_id"]
    contract = student.get(f"/api/contracts/{contract_id}").json()
    assert "ДОГОВІР НАЙМУ" in contract["body"] and contract["status"] == "pending_signature"
    assert student.post(f"/api/contracts/{contract_id}/sign",
                        {"full_name": "Хтось Інший", "agree": True}).status_code == 422
    response = student.post(f"/api/contracts/{contract_id}/sign",
                            {"full_name": student.full_name, "agree": True})
    assert response.status_code == 200 and response.json()["status"] == "signed"

    assert staff.post(f"/api/staff/{property_id}/applications/{application_id}/check-in").status_code == 200
    me = student.get("/api/me").json()
    assert me["residency"]["place_id"] == place_id
    assert student.get("/api/tenancy").json()["contract_number"] == contract["number"]
    assert student.get("/api/chat/channels").status_code == 200

    # Виселення закриває доступ до спільноти.
    student_id = me["residency"]["student_id"]
    assert staff.post(f"/api/staff/{property_id}/residents/{student_id}/check-out",
                      {"reason": "Завершення навчального року"}).status_code == 204
    assert student.get("/api/me").json()["residency"] is None
    assert student.get("/api/chat/channels").status_code == 403


def test_same_place_cannot_be_offered_twice(client, staff, property_id):
    first = _apply(register(client), property_id)
    second = _apply(register(client), property_id)
    place_id = staff.get(f"/api/staff/{property_id}/applications/{first}/free-places").json()[0]["place_id"]

    def offer(application_id):
        return staff.post(f"/api/staff/{property_id}/applications/{application_id}/offer",
                          {"place_id": place_id}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(offer, [first, second]))
    assert results == [204, 409]


def test_decline_returns_place_and_rejection(client, staff, property_id):
    student = register(client)
    application_id = _apply(student, property_id)
    place_id = staff.get(f"/api/staff/{property_id}/applications/{application_id}/free-places").json()[0]["place_id"]
    staff.post(f"/api/staff/{property_id}/applications/{application_id}/offer", {"place_id": place_id})
    assert student.post(f"/api/applications/{application_id}/decline").status_code == 204
    free_ids = {p["place_id"] for p in staff.get(f"/api/staff/{property_id}/free-places").json()}
    assert place_id in free_ids

    other = register(client)
    other_id = _apply(other, property_id)
    assert staff.post(f"/api/staff/{property_id}/applications/{other_id}/reject",
                      {"reason": "Немає підтвердження навчання"}).status_code == 204
    status = other.get("/api/applications/my").json()[0]["status"]
    assert status == "rejected"


def test_expired_offer_frees_place(client, staff, property_id):
    student = register(client)
    application_id = _apply(student, property_id)
    place_id = staff.get(f"/api/staff/{property_id}/applications/{application_id}/free-places").json()[0]["place_id"]
    staff.post(f"/api/staff/{property_id}/applications/{application_id}/offer", {"place_id": place_id})
    db.execute("UPDATE housing_applications SET offer_expires_at = now() - interval '1 minute' "
               "WHERE application_id = %s", (application_id,))
    assert student.get("/api/applications/my").json()[0]["status"] == "expired"
    assert student.post(f"/api/applications/{application_id}/accept").status_code == 409


def test_claim_flow_and_condition_report(client, staff, property_id):
    user = settle_new_resident(client, staff, property_id, first="Соломія")
    tenancy = user.get("/api/tenancy").json()
    assert tenancy["room_number"] and tenancy["condition_report"] is None
    items = [{"item": name, "state": "ok"} for name in tenancy["condition_items"]]
    items[0] = {"item": items[0]["item"], "state": "issue", "note": "Скрипить"}
    assert user.post("/api/tenancy/condition-report", {"items": items}).status_code == 201
    assert user.post("/api/tenancy/condition-report", {"items": items}).status_code == 409
    reports = staff.get(f"/api/staff/{property_id}/condition-reports").json()
    assert any(r["issues"] == 1 and r["first_name"] == "Соломія" for r in reports)


def test_room_capacity_cannot_shrink_below_occupied(staff, property_id):
    rooms = staff.get(f"/api/staff/{property_id}/rooms").json()
    room = next(r for r in rooms if r["capacity"] == 3 and r["places"][-1]["occupant"])
    response = staff.patch(f"/api/staff/{property_id}/rooms/{room['room_id']}", {
        "room_number": room["room_number"], "floor": room["floor"], "capacity": 2,
        "room_type_id": room["room_type_id"], "is_available": True})
    assert response.status_code == 409

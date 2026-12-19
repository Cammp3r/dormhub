"""Автентифікація, сесії та розмежування доступу."""
from conftest import Api, login, register


def test_register_login_logout(client):
    api = register(client, first="Ірина")
    me = api.get("/api/me").json()
    assert me["user"]["first_name"] == "Ірина"
    assert me["residency"] is None and me["staff_properties"] == []

    email = me["user"]["email"]
    assert client.post("/api/auth/login", json={"email": email, "password": "wrong-pass1"}).status_code == 401
    second = login(client, email.upper(), "secret123")  # email без урахування регістру
    assert second.post("/api/auth/logout").status_code == 204
    assert second.get("/api/me").status_code == 401
    assert api.get("/api/me").status_code == 200  # інші сесії не зачеплено


def test_duplicate_email_and_weak_password(client):
    api = register(client)
    email = api.get("/api/me").json()["user"]["email"]
    response = client.post("/api/auth/register", json={
        "email": email, "password": "secret123", "first_name": "А", "last_name": "Б"})
    assert response.status_code == 409
    response = client.post("/api/auth/register", json={
        "email": "weak@example.com", "password": "12345678", "first_name": "А", "last_name": "Б"})
    assert response.status_code == 422


def test_reset_password_rejects_unknown_token(client):
    assert client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"}).status_code == 204
    response = client.post("/api/auth/reset-password", json={"token": "x" * 40, "password": "newpass123"})
    assert response.status_code == 400


def test_change_password_revokes_other_sessions(client):
    api = register(client)
    email = api.get("/api/me").json()["user"]["email"]
    other = login(client, email, "secret123")
    response = api.post("/api/me/password", {"current_password": "secret123", "new_password": "another123"})
    assert response.status_code == 204
    assert other.get("/api/me").status_code == 401
    assert api.get("/api/me").status_code == 200
    login(client, email, "another123")


def test_requires_token(client):
    assert client.get("/api/home").status_code == 401
    assert Api(client, "bogus").get("/api/home").status_code == 401


def test_demo_login(client):
    response = client.post("/api/auth/demo-login", json={"role": "staff"})
    assert response.status_code == 200
    assert response.json()["me"]["staff_properties"][0]["role"] == "staff"


def test_staff_endpoints_forbidden_for_students(client, resident, property_id, other_property_id, staff):
    applicant = register(client)
    assert applicant.get(f"/api/staff/{property_id}/applications").status_code == 403
    assert resident.get(f"/api/staff/{property_id}/residents").status_code == 403
    # Комендант однієї резиденції не керує іншою.
    assert staff.get(f"/api/staff/{other_property_id}/residents").status_code == 403
    assert staff.get(f"/api/staff/{property_id}/residents").status_code == 200


def test_technician_cannot_manage_housing(technician, property_id):
    assert technician.get(f"/api/staff/{property_id}/applications").status_code == 403
    assert technician.get(f"/api/staff/{property_id}/maintenance").status_code == 200


def test_non_resident_has_no_community(client):
    applicant = register(client)
    assert applicant.get("/api/chat/channels").status_code == 403
    assert applicant.get("/api/announcements").status_code == 403
    assert applicant.post("/api/maintenance", {"category": "Інше", "description": "Тест опису"}).status_code == 403


def test_manager_can_manage_only_technicians(client, staff, property_id):
    newcomer = register(client)
    email = newcomer.get("/api/me").json()["user"]["email"]
    assert staff.get(f"/api/admin/properties/{property_id}/staff").status_code == 200
    # Призначити коменданта може лише адміністратор організації.
    response = staff.post(f"/api/admin/properties/{property_id}/staff", {"email": email, "role": "staff"})
    assert response.status_code == 403
    assert staff.post(f"/api/admin/properties/{property_id}/staff", {"email": email, "role": "technician"}).status_code == 201
    team = staff.get(f"/api/admin/properties/{property_id}/staff").json()
    tech = next(m for m in team if m["email"] == email)
    own = next(m for m in team if m["role"] == "staff")
    assert staff.delete(f"/api/admin/properties/{property_id}/staff/{own['assignment_id']}").status_code == 403
    assert staff.delete(f"/api/admin/properties/{property_id}/staff/{tech['assignment_id']}").status_code == 204

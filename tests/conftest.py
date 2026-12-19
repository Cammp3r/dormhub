"""Інтеграційні тести на окремій базі PostgreSQL (TEST_DB_NAME, за замовчуванням gurtom_test).

База перестворюється на початку сесії, застосовуються міграції й демо-дані.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DB_NAME"] = os.environ.get("TEST_DB_NAME", "gurtom_test")
os.environ["DEMO_MODE"] = "true"
os.environ["UPLOAD_DIR"] = str(ROOT / ".pytest_uploads")

import psycopg2  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import database as db  # noqa: E402
from backend.config import settings  # noqa: E402

PASSWORD = "Gurtom2026"
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f"
       b"\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND"
       b"\xaeB`\x82")


def _recreate_database():
    conn = psycopg2.connect(**{**db.connection_settings(), "dbname": "postgres"})
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(f'DROP DATABASE IF EXISTS "{settings.db_name}" WITH (FORCE)')
        cur.execute(f'CREATE DATABASE "{settings.db_name}"')
    conn.close()


@pytest.fixture(scope="session")
def client():
    assert settings.db_name != "dormhub", "Тести не повинні працювати з робочою базою"
    _recreate_database()
    db.close_pool()
    db.init_pool()
    import migrate
    from scripts import seed_demo

    migrate.run(verbose=False)
    with db.transaction():
        seed_demo.seed()
    from backend.api import app

    with TestClient(app) as test_client:
        yield test_client
    db.close_pool()


class Api:
    """Тонка обгортка над TestClient з токеном конкретного користувача."""

    def __init__(self, client: TestClient, token: str | None = None):
        self.client = client
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    def get(self, url, **kw):
        return self.client.get(url, headers=self.headers, **kw)

    def post(self, url, json=None, **kw):
        return self.client.post(url, json=json, headers=self.headers, **kw)

    def put(self, url, json=None, **kw):
        return self.client.put(url, json=json, headers=self.headers, **kw)

    def patch(self, url, json=None, **kw):
        return self.client.patch(url, json=json, headers=self.headers, **kw)

    def delete(self, url, **kw):
        return self.client.delete(url, headers=self.headers, **kw)


def login(client: TestClient, email: str, password: str = PASSWORD) -> Api:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return Api(client, response.json()["access_token"])


_counter = iter(range(1, 100000))


def register(client: TestClient, first="Тест", last=None) -> Api:
    n = next(_counter)
    last = last or f"Користувач{n}"
    response = client.post("/api/auth/register", json={
        "email": f"test{n}@example.com", "password": "secret123", "first_name": first, "last_name": last,
    })
    assert response.status_code == 201, response.text
    api = Api(client, response.json()["access_token"])
    api.full_name = f"{first} {last}"
    api.user_id = response.json()["me"]["user"]["user_id"]
    return api


@pytest.fixture
def staff(client):
    return login(client, "komendant.demo@gurtom.app")


@pytest.fixture
def resident(client):
    return login(client, "olena.demo@gurtom.app")


@pytest.fixture
def technician(client):
    return login(client, "tekhnik.demo@gurtom.app")


@pytest.fixture
def property_id(client):
    return db.fetch_val("SELECT property_id FROM properties WHERE join_code = 'GURTOM04'")


@pytest.fixture
def other_property_id(client):
    return db.fetch_val("SELECT property_id FROM properties WHERE join_code = 'PODILSKA'")


def settle_new_resident(client, staff_api: Api, property_id: int, first="Новий") -> Api:
    """Реєструє користувача й поселяє його через запит «я тут живу»."""
    user = register(client, first=first)
    room = db.fetch_one(
        """
        SELECT r.room_number FROM room_places rp JOIN rooms r ON r.room_id = rp.room_id
        WHERE r.property_id = %s AND rp.place_number <= r.capacity
          AND NOT EXISTS (SELECT 1 FROM students s WHERE s.place_id = rp.place_id)
          AND NOT EXISTS (SELECT 1 FROM housing_applications a WHERE a.offered_place_id = rp.place_id
                          AND a.status IN ('offered', 'accepted', 'signed'))
        ORDER BY r.room_number LIMIT 1
        """,
        (property_id,),
    )
    code = db.fetch_val("SELECT join_code FROM properties WHERE property_id = %s", (property_id,))
    response = user.post("/api/claims", {"join_code": code, "room_number": room["room_number"]})
    assert response.status_code == 201, response.text
    claim_id = response.json()["claim_id"]
    response = staff_api.post(f"/api/staff/{property_id}/claims/{claim_id}/decide", {"approve": True})
    assert response.status_code == 204, response.text
    return user

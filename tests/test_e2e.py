import json
import os
import unittest
from urllib.error import URLError
from urllib.request import urlopen

from data import repository as repo


class ResidentApiEndToEndTests(unittest.TestCase):
    def test_seeded_resident_can_use_api_flow(self):
        base_url = os.environ.get(
            "API_BASE_URL",
            "http://127.0.0.1:8000",
        ).rstrip("/")
        first_name = os.environ.get("E2E_FIRST_NAME", "Демо")
        last_name = os.environ.get("E2E_LAST_NAME", "Студент")

        try:
            with urlopen(f"{base_url}/health/ready", timeout=5) as response:
                readiness = json.loads(response.read().decode("utf-8"))
        except URLError as error:
            self.fail(f"DormHub API is not reachable at {base_url}: {error}")

        self.assertEqual(readiness, {"status": "ready", "database": "connected"})

        user = repo.login(first_name, last_name)
        self.addCleanup(repo.logout)
        user_id = user["user_id"]
        self.assertEqual(user["first_name"], first_name)
        self.assertEqual(user["last_name"], last_name)

        profile = repo.get_user(user_id)
        self.assertEqual(profile["user_id"], user_id)
        self.assertEqual(profile["status"], "active")

        room = repo.get_my_room(user_id)
        self.assertIn("student", room)
        self.assertIn("room", room)
        self.assertIn("roommates", room)

        vacancies = repo.get_vacancies()
        self.assertIsInstance(vacancies, list)
        for vacancy in vacancies:
            expected_fields = {
                "vacancy_id",
                "company_name",
                "job_name",
                "application_status",
                "can_apply",
            }
            self.assertTrue(
                expected_fields.issubset(vacancy),
                f"Unexpected vacancy response: {vacancy}",
            )


if __name__ == "__main__":
    unittest.main()

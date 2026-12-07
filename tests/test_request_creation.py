import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

from backend import repository as backend_repository
from backend import services
from backend.api import app
from backend.models import Student
from backend.routes.community import delete_request as delete_request_route
from backend.schemas import MaintenanceRequestCreate
from data import repository as client_repository
from ui.module_c.requests_page import _format_timestamp


class RequestCreationTests(unittest.TestCase):
    def test_service_trims_fields_before_repository_call(self):
        payload = MaintenanceRequestCreate(
            category=" Сантехніка ",
            description=" Протікає кран ",
        )
        with patch(
            "backend.services.repository.create_request",
            return_value=42,
        ) as create_request:
            request_id = services.create_request(7, payload)

        self.assertEqual(request_id, 42)
        create_request.assert_called_once_with(7, "Сантехніка", "Протікає кран")

    def test_service_rejects_whitespace_only_fields(self):
        cases = (
            ("   ", "Проблема", "Оберіть категорію звернення"),
            ("Опалення", "   ", "Опишіть проблему"),
        )
        for category, description, error in cases:
            payload = MaintenanceRequestCreate(
                category=category,
                description=description,
            )
            with self.subTest(error=error):
                with patch(
                    "backend.services.repository.create_request"
                ) as create_request:
                    with self.assertRaisesRegex(ValueError, error):
                        services.create_request(7, payload)

                create_request.assert_not_called()

    def test_timestamp_formatter_accepts_api_iso_string(self):
        self.assertEqual(
            _format_timestamp("2026-05-14T09:30:45+00:00"),
            "14.05.2026 09:30",
        )

    def test_openapi_exposes_authenticated_request_creation_route(self):
        operation = app.openapi()["paths"]["/requests"]["post"]

        self.assertIn("requestBody", operation)
        self.assertIn("security", operation)
        self.assertEqual(
            operation["responses"]["201"]["description"],
            "Successful Response",
        )

    def test_repository_rejects_nonresident_request_author(self):
        with patch.object(
            backend_repository,
            "_transaction",
            return_value=nullcontext(),
        ):
            with patch.object(
                backend_repository,
                "_resident",
                side_effect=PermissionError(
                    "Ця операція доступна лише мешканцям"
                ),
            ) as resident:
                with self.assertRaisesRegex(PermissionError, "лише мешканцям"):
                    backend_repository.create_request(
                        7,
                        "Сантехніка",
                        "Протікає кран",
                    )

        resident.assert_called_once_with(7)

    def test_repository_rejects_resident_without_room(self):
        query = Mock()
        query.join.return_value = query
        query.where.return_value = query
        query.dicts.return_value = query
        query.first.return_value = {"room_id": None, "dorm_id": None}
        with patch.object(
            backend_repository,
            "_transaction",
            return_value=nullcontext(),
        ):
            with patch.object(backend_repository, "_resident", return_value=19):
                with patch.object(Student, "select", return_value=query):
                    with self.assertRaisesRegex(ValueError, "заселеним у кімнату"):
                        backend_repository.create_request(
                            7,
                            "Сантехніка",
                            "Протікає кран",
                        )

    def test_openapi_exposes_admin_request_deletion(self):
        operation = app.openapi()["paths"]["/requests/{request_id}"]["delete"]

        self.assertIn("security", operation)
        self.assertEqual(
            operation["responses"]["204"]["description"],
            "Successful Response",
        )

    def test_delete_route_returns_no_content(self):
        with patch("backend.routes.community.services.delete_request") as delete_request:
            response = delete_request_route(request_id=42, user_id=7)

        self.assertEqual(response.status_code, 204)
        delete_request.assert_called_once_with(7, 42)

    def test_client_posts_request_fields_to_api(self):
        with patch.object(
            client_repository,
            "_request",
            return_value={"request_id": 42},
        ) as request:
            result = client_repository.create_request(
                "Сантехніка",
                "Протікає кран",
            )

        self.assertEqual(result, {"request_id": 42})
        request.assert_called_once_with(
            "POST",
            "/requests",
            {"category": "Сантехніка", "description": "Протікає кран"},
        )

    def test_client_deletes_request(self):
        with patch.object(client_repository, "_request") as request:
            client_repository.delete_request(42)

        request.assert_called_once_with("DELETE", "/requests/42")


if __name__ == "__main__":
    unittest.main()

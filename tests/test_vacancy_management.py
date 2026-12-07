import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

from backend import repository as backend_repository
from backend import services
from backend.api import app
from backend.models import Vacancy
from backend.routes.vacancies import delete_vacancy as delete_vacancy_route
from backend.routes.vacancies import update_vacancy as update_vacancy_route
from backend.schemas import VacancyUpdate
from data import repository as client_repository


class VacancyManagementTests(unittest.TestCase):
    def test_service_trims_and_passes_only_updated_fields(self):
        payload = VacancyUpdate(company_name=" Example ")
        with patch(
            "backend.services.repository.update_vacancy"
        ) as update_vacancy:
            services.update_vacancy(7, 12, payload)

        update_vacancy.assert_called_once_with(7, 12, "Example", None)

    def test_service_rejects_empty_update(self):
        payload = VacancyUpdate()
        with patch(
            "backend.services.repository.update_vacancy"
        ) as update_vacancy:
            with self.assertRaisesRegex(ValueError, "щонайменше одне поле"):
                services.update_vacancy(7, 12, payload)

        update_vacancy.assert_not_called()

    def test_service_rejects_whitespace_only_updated_value(self):
        payload = VacancyUpdate(job_name="   ")
        with patch(
            "backend.services.repository.update_vacancy"
        ) as update_vacancy:
            with self.assertRaisesRegex(ValueError, "Назва вакансії"):
                services.update_vacancy(7, 12, payload)

        update_vacancy.assert_not_called()

    def test_repository_update_requires_admin(self):
        with patch.object(
            backend_repository,
            "_transaction",
            return_value=nullcontext(),
        ):
            with patch.object(
                backend_repository,
                "_admin_dorm_id",
                side_effect=PermissionError("Лише адміністратор"),
            ):
                with patch.object(Vacancy, "select") as select:
                    with self.assertRaisesRegex(
                        PermissionError,
                        "Лише адміністратор",
                    ):
                        backend_repository.update_vacancy(
                            7,
                            12,
                            company_name="New name",
                        )

        select.assert_not_called()

    def test_repository_updates_only_provided_fields(self):
        select_query = Mock()
        select_query.where.return_value = select_query
        select_query.for_update.return_value = select_query
        select_query.first.return_value = Mock()
        update_query = Mock()
        update_query.where.return_value = update_query

        with patch.object(
            backend_repository,
            "_transaction",
            return_value=nullcontext(),
        ):
            with patch.object(backend_repository, "_admin_dorm_id", return_value=3):
                with patch.object(
                    Vacancy,
                    "select",
                    return_value=select_query,
                ):
                    with patch.object(
                        Vacancy,
                        "update",
                        return_value=update_query,
                    ) as update:
                        backend_repository.update_vacancy(
                            7,
                            12,
                            company_name="New name",
                        )

        update.assert_called_once_with(company_name="New name")
        update_query.execute.assert_called_once_with()

    def test_repository_delete_deletes_vacancy_after_admin_check(self):
        vacancy = Mock()
        query = Mock()
        query.where.return_value = query
        query.for_update.return_value = query
        query.first.return_value = vacancy

        with patch.object(
            backend_repository,
            "_transaction",
            return_value=nullcontext(),
        ):
            with patch.object(backend_repository, "_admin_dorm_id", return_value=3):
                with patch.object(Vacancy, "select", return_value=query):
                    backend_repository.delete_vacancy(7, 12)

        vacancy.delete_instance.assert_called_once_with()

    def test_admin_routes_are_authenticated_and_return_no_content(self):
        update = app.openapi()["paths"]["/admin/vacancies/{vacancy_id}"]["patch"]
        delete = app.openapi()["paths"]["/admin/vacancies/{vacancy_id}"]["delete"]
        self.assertIn("security", update)
        self.assertIn("requestBody", update)
        self.assertEqual(update["responses"]["204"]["description"], "Successful Response")
        self.assertIn("security", delete)
        self.assertEqual(delete["responses"]["204"]["description"], "Successful Response")

        with patch("backend.routes.vacancies.services.update_vacancy") as update_service:
            response = update_vacancy_route(
                payload=VacancyUpdate(job_name="New title"),
                vacancy_id=12,
                user_id=7,
            )
        self.assertEqual(response.status_code, 204)
        update_service.assert_called_once()

        with patch("backend.routes.vacancies.services.delete_vacancy") as delete_service:
            response = delete_vacancy_route(vacancy_id=12, user_id=7)
        self.assertEqual(response.status_code, 204)
        delete_service.assert_called_once_with(7, 12)

    def test_client_calls_admin_vacancy_routes(self):
        with patch.object(client_repository, "_request") as request:
            client_repository.update_vacancy(12, job_name="New title")
            request.assert_called_once_with(
                "PATCH",
                "/admin/vacancies/12",
                {"job_name": "New title"},
            )

            request.reset_mock()
            client_repository.delete_vacancy(12)
            request.assert_called_once_with("DELETE", "/admin/vacancies/12")


if __name__ == "__main__":
    unittest.main()

from data import repository as repo
from ui import theme
from ui.forms import DataPage, button, label


APPLICATION_STATUSES = {
    "submitted": "Подано",
    "accepted": "Прийнято",
    "rejected": "Відхилено",
}


class VacanciesPage(DataPage):
    def __init__(self, master, user):
        super().__init__(master, user)
        self.page = 0
        self.render()

    def render(self):
        self.clear("Вакансії")
        vacancies, self.page = self.load_page(
            repo.get_vacancies,
            self.page,
        )
        if not vacancies:
            self.empty("Вакансій поки немає.")
            return

        for vacancy in vacancies:
            card = theme.card(self)
            label(card, vacancy["job_name"], bold=True)
            label(card, vacancy["company_name"])

            application_status = vacancy["application_status"]
            if application_status:
                status = APPLICATION_STATUSES.get(
                    application_status,
                    application_status,
                )
                label(card, f"Статус заявки: {status}")
            elif vacancy["can_apply"]:
                button(
                    card,
                    "Подати заявку",
                    lambda vacancy_id=vacancy["vacancy_id"]: self.apply(vacancy_id),
                )

        self.render_pagination(vacancies, self.page, self.set_page)

    def set_page(self, page):
        self.page = page

    def apply(self, vacancy_id):
        self.run(lambda: repo.apply_for_vacancy(vacancy_id))

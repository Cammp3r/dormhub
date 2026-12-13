from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk

from data import repository as repo
from ui import theme
from ui.forms import DataPage, Form, button, label


def _format_timestamp(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value.strftime("%d.%m.%Y %H:%M")


class RequestsPage(DataPage):
    def __init__(self, master, user, admin=False):
        super().__init__(master, user)
        self.admin = admin
        self.status_filter = 'Усі'
        self.page = 0
        self.render()

    def render(self):
        self.clear('Звернення гуртожитку' if self.admin else 'Мої звернення')
        if self.admin:
            menu = ctk.CTkOptionMenu(self, values=['Усі'] + repo.get_request_statuses(), command=self.filter)
            menu.set(self.status_filter)
            menu.pack(anchor='w', padx=24, pady=4)
            report = repo.get_repeated_request_report()
            if report:
                card = theme.card(self)
                label(card, 'Аналітика повторних звернень', bold=True)
                for row in report:
                    floor = f"поверх {row['floor']}" if row['floor'] is not None else 'поверх не вказано'
                    label(
                        card,
                        f"{row['category']}, {floor}: "
                        f"{row['request_count']} звернення, "
                        f"{row['resident_count']} мешканців; "
                        f"ранг у категорії: {row['category_rank']}",
                    )
        if not self.admin:
            button(self, 'Створити звернення', lambda: self.guard(self.create))
        rows, self.page = self.load_page(repo.get_requests, self.page, status=self.status_filter)
        if not rows:
            self.empty()
        for row in rows:
            card = theme.card(self)
            label(card, f"№{row['request_id']}, {row['category']}, {row['status']}", bold=True)
            room = (
                f"Кімната {row['room_number']}"
                if row['room_number']
                else "Без кімнати"
            )
            label(card, f"{room}, {row['author_name']}")
            label(card, row['description'])
            for entry in row['history']:
                changed_at = _format_timestamp(entry['changed_at'])
                label(card, f"{changed_at}, {entry['status']}, "
                      f"{entry['changed_by_name']}\n{entry['response']}")
            if self.admin:
                button(card, 'Опрацювати', lambda r=row: self.guard(lambda: self.edit(r)))
                button(
                    card,
                    'Видалити',
                    lambda r=row: self.guard(lambda: self.delete(r)),
                )
        self.render_pagination(rows, self.page, self.set_page)

    def set_page(self, page):
        self.page = page

    def filter(self, value):
        self.status_filter = value
        self.page = 0
        self.run(lambda: None)

    def create(self):
        categories = repo.get_request_categories()
        if not categories:
            self.empty('У базі немає категорій звернень. Зверніться до адміністрації.')
            return
        def save(values):
            repo.create_request(**values)
        Form(self, 'Нове звернення', [
            ('category', 'Категорія', categories[0], categories),
            ('description', 'Опишіть проблему', '', 'text')], save, self.render)

    def edit(self, row):
        def save(values):
            repo.update_request(row['request_id'], **values)
        Form(self, f"Звернення №{row['request_id']}", [
            ('status', 'Статус', row['status'], repo.get_request_statuses()),
            ('response', 'Відповідь / причина зміни', '', 'text')], save, self.render)

    def delete(self, row):
        confirmed = messagebox.askyesno(
            'Видалити звернення',
            f"Видалити звернення №{row['request_id']}?",
            parent=self.winfo_toplevel(),
        )
        if confirmed:
            repo.delete_request(row['request_id'])
            self.render()

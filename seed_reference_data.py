"""Ініціалізація робочих категорій і статусів звернень."""
from peewee import DatabaseError

from backend.database import transaction
from backend.models import RequestCategory, RequestStatus


REQUEST_CATEGORIES = (
    ("Сантехніка", 1),
    ("Електрика", 2),
    ("Меблі", 3),
    ("Інтернет", 4),
    ("Прибирання", 5),
    ("Інше", 6),
)

REQUEST_STATUSES = (
    ("Нова", 1),
    ("Прийнята", 2),
    ("В роботі", 3),
    ("Виконана", 4),
    ("Закрита", 5),
    ("Скасована", 6),
)


def seed_reference_data():
    with transaction():
        RequestCategory.insert_many(
            [
                {"name": name, "sort_order": sort_order}
                for name, sort_order in REQUEST_CATEGORIES
            ]
        ).on_conflict_ignore().execute()
        RequestStatus.insert_many(
            [
                {"name": name, "sort_order": sort_order, "is_initial": False}
                for name, sort_order in REQUEST_STATUSES
            ]
        ).on_conflict_ignore().execute()
        RequestStatus.update(is_initial=False).where(
            RequestStatus.is_initial & (RequestStatus.name != "Нова")
        ).execute()
        RequestStatus.update(is_initial=True).where(
            (RequestStatus.name == "Нова") & ~RequestStatus.is_initial
        ).execute()


def main():
    try:
        seed_reference_data()
    except (RuntimeError, DatabaseError) as error:
        print(f"Не вдалося ініціалізувати довідники: {error}")
        return 1
    print("Категорії та статуси звернень готові.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

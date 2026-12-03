"""Ініціалізація робочих категорій і статусів звернень."""
from psycopg2 import Error as DatabaseError

from db import get_db_connection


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
    connection = get_db_connection()
    if connection is None:
        raise RuntimeError("Не вдалося підключитися до бази даних")
    try:
        with connection:
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO request_categories (name, sort_order)
                    VALUES (%s, %s)
                    ON CONFLICT (name) DO NOTHING
                    """,
                    REQUEST_CATEGORIES,
                )
                cursor.executemany(
                    """
                    INSERT INTO request_statuses (name, sort_order, is_initial)
                    VALUES (%s, %s, FALSE)
                    ON CONFLICT (name) DO NOTHING
                    """,
                    REQUEST_STATUSES,
                )
                cursor.execute(
                    """
                    UPDATE request_statuses
                    SET is_initial = FALSE
                    WHERE is_initial AND name <> %s
                    """,
                    ("Нова",),
                )
                cursor.execute(
                    """
                    UPDATE request_statuses
                    SET is_initial = TRUE
                    WHERE name = %s AND NOT is_initial
                    """,
                    ("Нова",),
                )
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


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

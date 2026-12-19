"""Створює (або підвищує) оператора платформи - суперадміністратора.

    python scripts/create_admin.py                       # інтерактивно
    python scripts/create_admin.py --email a@b.ua --first-name Ім'я --last-name Прізвище
Пароль запитується без відображення на екрані.
"""
import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import database as db  # noqa: E402
from backend.security import hash_password, validate_password  # noqa: E402
import migrate  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Створити суперадміністратора")
    parser.add_argument("--email")
    parser.add_argument("--first-name")
    parser.add_argument("--last-name")
    args = parser.parse_args()

    email = (args.email or input("Email: ")).strip().lower()
    db.init_pool()
    migrate.run(verbose=False)
    with db.transaction():
        user_id = db.fetch_val("SELECT user_id FROM users WHERE lower(email) = %s", (email,))
        if user_id is None:
            first = (args.first_name or input("Ім'я: ")).strip()
            last = (args.last_name or input("Прізвище: ")).strip()
            password = getpass.getpass("Пароль: ")
            if password != getpass.getpass("Повторіть пароль: "):
                print("Паролі не збігаються.")
                return 1
            validate_password(password)
            user_id = db.fetch_val(
                "INSERT INTO users (first_name, last_name, email, password_hash) VALUES (%s, %s, %s, %s) "
                "RETURNING user_id",
                (first, last, email, hash_password(password)),
            )
            print(f"Створено користувача {email}.")
        if db.fetch_val("SELECT 1 FROM role_assignments WHERE user_id = %s AND role = 'superadmin'", (user_id,)):
            print("Цей користувач уже суперадміністратор.")
            return 0
        db.execute("INSERT INTO role_assignments (user_id, role) VALUES (%s, 'superadmin')", (user_id,))
    print("Готово: роль суперадміністратора призначено.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as error:
        print(f"Помилка: {error}")
        raise SystemExit(1)

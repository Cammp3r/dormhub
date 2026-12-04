"""Додавання тестових студентів у гуртожиток адміністратора."""
from datetime import date

from peewee import DatabaseError

from backend.database import transaction
from backend.models import DormAdmin, Student, User


DEMO_RESIDENTS = (
    ("Демо", "Студент", "demo.student@example.com", "2003-04-12", 2022),
    ("Тест", "Мешканець", "test.resident@example.com", "2004-09-21", 2023),
    ("Анна", "Коваль", "anna.koval@example.com", "2002-11-08", 2021),
)


def seed_demo_residents():
    with transaction():
        admin = DormAdmin.select(DormAdmin.dorm_id).order_by(DormAdmin.admin_id).first()
        if admin is None:
            raise RuntimeError("Спочатку створіть адміністратора через setup_admin.py")

        for first_name, last_name, email, birth_date, enrollment_year in DEMO_RESIDENTS:
            user = User.get_or_none(User.email == email)
            if user is None:
                user = User.create(
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    date_of_birth=date.fromisoformat(birth_date),
                    dorm=admin.dorm_id,
                )
            Student.insert(
                user=user.user_id,
                enrollment_year=enrollment_year,
            ).on_conflict_ignore().execute()


def main():
    try:
        seed_demo_residents()
    except (RuntimeError, DatabaseError) as error:
        print(f"Не вдалося додати тестових мешканців: {error}")
        return 1
    print("Тестових мешканців додано або вони вже існують.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

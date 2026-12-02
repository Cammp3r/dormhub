from contextlib import contextmanager
from contextvars import ContextVar

from psycopg2.extras import RealDictCursor

from db import get_db_connection


_current_user_id = ContextVar("dormhub_current_user_id", default=None)


@contextmanager
def user_context(user_id):
    token = _current_user_id.set(user_id)
    try:
        yield
    finally:
        _current_user_id.reset(token)


@contextmanager
def _transaction():
    connection = get_db_connection()
    if connection is None:
        raise RuntimeError("Не вдалося підключитися до бази даних")
    try:
        with connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                yield cursor
    finally:
        connection.close()


def _actor(cursor):
    user_id = _current_user_id.get()
    if user_id is None:
        raise PermissionError("Увійдіть до акаунта")
    cursor.execute(
        "SELECT user_id, status FROM users WHERE user_id = %s FOR SHARE",
        (user_id,),
    )
    user = cursor.fetchone()
    if user is None or user["status"] != "active":
        raise PermissionError("Акаунт не знайдений або неактивний")
    return user


def login(first_name, last_name):
    first_name = first_name.strip()
    last_name = last_name.strip()
    if not first_name or not last_name:
        raise ValueError("Введіть ім’я та прізвище")
    if len(first_name) > 50 or len(last_name) > 50:
        raise ValueError("Ім’я та прізвище мають містити до 50 символів")

    with _transaction() as cursor:
        cursor.execute(
            """
            SELECT user_id, first_name, last_name, email, date_of_birth,
                   registration_date, status, dorm_id
            FROM users
            WHERE LOWER(first_name) = LOWER(%s)
              AND LOWER(last_name) = LOWER(%s)
              AND status = 'active'
            ORDER BY user_id
            LIMIT 2
            """,
            (first_name, last_name),
        )
        users = cursor.fetchall()
    if not users:
        raise ValueError("Користувача з таким ім’ям та прізвищем не знайдено")
    if len(users) > 1:
        raise ValueError(
            "Знайдено кілька акаунтів із цим ім’ям та прізвищем. "
            "Зверніться до адміністратора."
        )
    return users[0]


def create_api_session(token_hash, user_id, expires_at):
    with _transaction() as cursor:
        cursor.execute(
            """
            INSERT INTO api_sessions (token_hash, user_id, expires_at)
            SELECT %s, user_id, %s
            FROM users
            WHERE user_id = %s AND status = 'active'
            RETURNING user_id
            """,
            (token_hash, expires_at, user_id),
        )
        if cursor.fetchone() is None:
            raise PermissionError("Обліковий запис неактивний або не знайдений")


def get_api_session_user(token_hash):
    with _transaction() as cursor:
        cursor.execute(
            """
            SELECT sessions.user_id
            FROM api_sessions AS sessions
            JOIN users AS u ON u.user_id = sessions.user_id
            WHERE sessions.token_hash = %s
              AND sessions.revoked_at IS NULL
              AND sessions.expires_at > CURRENT_TIMESTAMP
              AND u.status = 'active'
            """,
            (token_hash,),
        )
        session = cursor.fetchone()
        return session["user_id"] if session else None


def revoke_api_session(token_hash):
    with _transaction() as cursor:
        cursor.execute(
            """
            UPDATE api_sessions
            SET revoked_at = CURRENT_TIMESTAMP
            WHERE token_hash = %s AND revoked_at IS NULL
            """,
            (token_hash,),
        )


def get_user(user_id):
    with _transaction() as cursor:
        actor = _actor(cursor)
        if actor["user_id"] != user_id:
            raise PermissionError("Не можна переглядати профіль іншого користувача")
        cursor.execute(
            """
            SELECT user_id, first_name, last_name, email, date_of_birth,
                   registration_date, status, dorm_id
            FROM users
            WHERE user_id = %s
            """,
            (user_id,),
        )
        return cursor.fetchone()


def is_dorm_admin(user_id):
    with _transaction() as cursor:
        actor = _actor(cursor)
        if actor["user_id"] != user_id:
            raise PermissionError("Не можна перевіряти права іншого користувача")
        cursor.execute(
            "SELECT 1 FROM dorm_admins WHERE user_id = %s LIMIT 1",
            (user_id,),
        )
        return cursor.fetchone() is not None


def update_profile(user_id, first_name, last_name, email):
    first_name = first_name.strip()
    last_name = last_name.strip()
    email = email.strip()
    if not first_name or not last_name or not email:
        raise ValueError("Усі поля мають бути заповнені")
    if len(first_name) > 50 or len(last_name) > 50 or len(email) > 150:
        raise ValueError("Перевищено допустиму довжину поля")

    with _transaction() as cursor:
        actor = _actor(cursor)
        if actor["user_id"] != user_id:
            raise PermissionError("Можна редагувати лише власний профіль")
        cursor.execute(
            """
            UPDATE users
            SET first_name = %s, last_name = %s, email = %s
            WHERE user_id = %s
            """,
            (first_name, last_name, email, user_id),
        )


def check_database_connection():
    with _transaction() as cursor:
        cursor.execute("SELECT 1 AS available")
        return cursor.fetchone()["available"] == 1


def setup_first_admin(dorm_number, address, first_name, last_name, email):
    try:
        dorm_number = int(dorm_number)
    except ValueError:
        raise ValueError("Номер гуртожитку має бути цілим числом") from None
    if dorm_number < 1:
        raise ValueError("Номер гуртожитку має бути більшим за нуль")

    address = address.strip()
    first_name = first_name.strip()
    last_name = last_name.strip()
    email = email.strip()
    if not address or len(address) > 150:
        raise ValueError("Адреса: заповніть поле (до 150 символів)")
    if not first_name or len(first_name) > 50:
        raise ValueError("Ім’я: заповніть поле (до 50 символів)")
    if not last_name or len(last_name) > 50:
        raise ValueError("Прізвище: заповніть поле (до 50 символів)")
    if not email or len(email) > 150:
        raise ValueError("Email: заповніть поле (до 150 символів)")

    with _transaction() as cursor:
        cursor.execute("LOCK TABLE dorm_admins IN EXCLUSIVE MODE")
        cursor.execute("SELECT 1 FROM dorm_admins LIMIT 1")
        if cursor.fetchone():
            raise ValueError("Адміністратора вже налаштовано. Використайте наявний акаунт.")
        cursor.execute(
            """
            INSERT INTO dorms (dorm_number, address)
            VALUES (%s, %s)
            ON CONFLICT (dorm_number) DO NOTHING
            """,
            (dorm_number, address),
        )
        cursor.execute(
            "SELECT dorm_id, address FROM dorms WHERE dorm_number = %s",
            (dorm_number,),
        )
        dorm = cursor.fetchone()
        if dorm["address"] != address:
            raise ValueError("Гуртожиток із цим номером уже має іншу адресу")
        cursor.execute(
            """
            INSERT INTO users (first_name, last_name, email, dorm_id)
            VALUES (%s, %s, %s, %s)
            RETURNING user_id
            """,
            (first_name, last_name, email, dorm["dorm_id"]),
        )
        user_id = cursor.fetchone()["user_id"]
        cursor.execute(
            "INSERT INTO dorm_admins (user_id, dorm_id) VALUES (%s, %s)",
            (user_id, dorm["dorm_id"]),
        )
        return user_id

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


def _admin_dorm_id(cursor, user_id):
    actor = _actor(cursor)
    if actor["user_id"] != user_id:
        raise PermissionError("Не можна виконувати цю дію від імені іншого користувача")
    cursor.execute(
        "SELECT dorm_id FROM dorm_admins WHERE user_id = %s",
        (user_id,),
    )
    assignment = cursor.fetchone()
    if assignment is None:
        raise PermissionError("Ця операція доступна лише адміністрації")
    return assignment["dorm_id"]


def _resident(cursor, user_id):
    actor = _actor(cursor)
    if actor["user_id"] != user_id:
        raise PermissionError("Не можна переглядати дані іншого мешканця")
    cursor.execute(
        "SELECT student_id FROM students WHERE user_id = %s",
        (user_id,),
    )
    student = cursor.fetchone()
    if student is None:
        raise PermissionError("Ця операція доступна лише мешканцям")
    return student["student_id"]


def get_resident(user_id):
    with _transaction() as cursor:
        student_id = _resident(cursor, user_id)
        cursor.execute(
            """
            SELECT s.student_id, u.user_id, u.first_name, u.last_name, u.email,
                   s.status AS student_status, s.enrollment_year,
                   s.room_id, r.room_number, s.place_id, p.place_number
            FROM students AS s
            JOIN users AS u ON u.user_id = s.user_id
            LEFT JOIN rooms AS r ON r.room_id = s.room_id
            LEFT JOIN room_places AS p ON p.place_id = s.place_id
            WHERE s.student_id = %s
            """,
            (student_id,),
        )
        return cursor.fetchone()


def get_residents(user_id, search=None, room_id=None, limit=50, offset=0):
    with _transaction() as cursor:
        dorm_id = _admin_dorm_id(cursor, user_id)
        cursor.execute(
            """
            SELECT s.student_id, u.user_id, u.first_name, u.last_name, u.email,
                   s.status AS student_status, s.enrollment_year,
                   s.room_id, r.room_number, s.place_id, p.place_number
            FROM students AS s
            JOIN users AS u ON u.user_id = s.user_id
            LEFT JOIN rooms AS r ON r.room_id = s.room_id
            LEFT JOIN room_places AS p ON p.place_id = s.place_id
            WHERE u.dorm_id = %s
              AND (%s IS NULL OR s.room_id = %s)
              AND (%s IS NULL OR CONCAT_WS(' ', u.first_name, u.last_name, u.email)
                   ILIKE %s)
            ORDER BY u.last_name, u.first_name, s.student_id
            LIMIT %s OFFSET %s
            """,
            (
                dorm_id,
                room_id,
                room_id,
                search,
                f"%{search}%" if search else None,
                limit,
                offset,
            ),
        )
        return cursor.fetchall()


def _user_dorm_id(cursor, user_id):
    actor = _actor(cursor)
    if actor["user_id"] != user_id:
        raise PermissionError("Не можна переглядати дані іншого користувача")
    cursor.execute(
        "SELECT dorm_id FROM dorm_admins WHERE user_id = %s",
        (user_id,),
    )
    admin = cursor.fetchone()
    if admin is not None:
        return admin["dorm_id"]
    cursor.execute("SELECT dorm_id FROM users WHERE user_id = %s", (user_id,))
    user = cursor.fetchone()
    if user and user["dorm_id"] is not None:
        return user["dorm_id"]
    cursor.execute(
        """
        SELECT r.dorm_id
        FROM students AS s
        JOIN rooms AS r ON r.room_id = s.room_id
        WHERE s.user_id = %s
        """,
        (user_id,),
    )
    current_room = cursor.fetchone()
    if current_room is None:
        raise PermissionError("Для акаунта не визначено гуртожиток")
    return current_room["dorm_id"]


def get_rooms(user_id):
    with _transaction() as cursor:
        dorm_id = _user_dorm_id(cursor, user_id)
        cursor.execute(
            """
            SELECT r.room_id, r.dorm_id, r.room_number, r.floor, r.capacity,
                   r.is_available, p.place_id, p.place_number, p.is_available AS place_available,
                   (s.student_id IS NOT NULL) AS occupied
            FROM rooms AS r
            LEFT JOIN room_places AS p ON p.room_id = r.room_id
            LEFT JOIN students AS s ON s.place_id = p.place_id
            WHERE r.dorm_id = %s
            ORDER BY r.room_number, p.place_number
            """,
            (dorm_id,),
        )
        rows = cursor.fetchall()
    rooms = {}
    for row in rows:
        room = rooms.setdefault(
            row["room_id"],
            {
                "room_id": row["room_id"],
                "dorm_id": row["dorm_id"],
                "room_number": row["room_number"],
                "floor": row["floor"],
                "capacity": row["capacity"],
                "is_available": row["is_available"],
                "occupied": 0,
                "places": [],
            },
        )
        if row["place_id"] is not None:
            occupied = row["occupied"]
            room["occupied"] += int(occupied)
            room["places"].append(
                {
                    "place_id": row["place_id"],
                    "place_number": row["place_number"],
                    "is_available": row["place_available"],
                    "occupied": occupied,
                }
            )
    return list(rooms.values())


def create_room(user_id, room_number, floor, capacity, is_available):
    room_number = room_number.strip()
    if not room_number or len(room_number) > 10:
        raise ValueError("Номер кімнати має містити від 1 до 10 символів")
    if not isinstance(capacity, int) or isinstance(capacity, bool) or not 1 <= capacity <= 4:
        raise ValueError("Місткість кімнати має бути від 1 до 4")
    with _transaction() as cursor:
        dorm_id = _admin_dorm_id(cursor, user_id)
        cursor.execute(
            """
            INSERT INTO rooms (dorm_id, room_number, floor, capacity, is_available)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING room_id
            """,
            (dorm_id, room_number, floor, capacity, is_available),
        )
        room_id = cursor.fetchone()["room_id"]
        cursor.executemany(
            "INSERT INTO room_places (room_id, place_number) VALUES (%s, %s)",
            [(room_id, number) for number in range(1, capacity + 1)],
        )
        return room_id


def update_room(user_id, room_id, room_number, floor, capacity, is_available):
    room_number = room_number.strip()
    if not room_number or len(room_number) > 10:
        raise ValueError("Номер кімнати має містити від 1 до 10 символів")
    if not isinstance(capacity, int) or isinstance(capacity, bool) or not 1 <= capacity <= 4:
        raise ValueError("Місткість кімнати має бути від 1 до 4")
    with _transaction() as cursor:
        dorm_id = _admin_dorm_id(cursor, user_id)
        cursor.execute(
            "SELECT capacity FROM rooms WHERE room_id = %s AND dorm_id = %s FOR UPDATE",
            (room_id, dorm_id),
        )
        room = cursor.fetchone()
        if room is None:
            raise ValueError("Кімнату не знайдено")
        previous_capacity = room["capacity"]
        if capacity < previous_capacity:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM room_places AS p
                    WHERE p.room_id = %s AND p.place_number > %s
                      AND (
                          EXISTS (SELECT 1 FROM students s WHERE s.place_id = p.place_id)
                          OR EXISTS (SELECT 1 FROM residencies h WHERE h.place_id = p.place_id)
                      )
                ) AS in_use
                """,
                (room_id, capacity),
            )
            if cursor.fetchone()["in_use"]:
                raise ValueError("Не можна зменшити місткість: місця використовуються або є в історії")
        cursor.execute(
            """
            UPDATE rooms
            SET room_number = %s, floor = %s, capacity = %s, is_available = %s
            WHERE room_id = %s AND dorm_id = %s
            """,
            (room_number, floor, capacity, is_available, room_id, dorm_id),
        )
        cursor.execute(
            """
            UPDATE room_places
            SET is_available = FALSE
            WHERE room_id = %s AND place_number > %s
            """,
            (room_id, capacity),
        )
        if capacity > previous_capacity:
            cursor.execute(
                """
                UPDATE room_places
                SET is_available = TRUE
                WHERE room_id = %s AND place_number > %s AND place_number <= %s
                """,
                (room_id, previous_capacity, capacity),
            )


def get_residencies(user_id, history=False):
    with _transaction() as cursor:
        actor = _actor(cursor)
        if actor["user_id"] != user_id:
            raise PermissionError("Не можна переглядати поселення іншого користувача")
        cursor.execute(
            "SELECT dorm_id FROM dorm_admins WHERE user_id = %s",
            (user_id,),
        )
        admin = cursor.fetchone()
        if admin:
            dorm_id = admin["dorm_id"]
            cursor.execute(
                """
                SELECT h.residency_id, h.student_id,
                       CONCAT_WS(' ', u.first_name, u.last_name) AS resident_name,
                       r.dorm_id, h.room_id, r.room_number, h.place_id, p.place_number,
                       h.started_at, h.ended_at, h.start_reason, h.end_reason
                FROM residencies AS h
                JOIN students AS s ON s.student_id = h.student_id
                JOIN users AS u ON u.user_id = s.user_id
                JOIN rooms AS r ON r.room_id = h.room_id
                JOIN room_places AS p ON p.place_id = h.place_id
                WHERE r.dorm_id = %s AND (%s OR h.ended_at IS NULL)
                ORDER BY h.started_at DESC, h.residency_id DESC
                """,
                (dorm_id, history),
            )
        else:
            student_id = _resident(cursor, user_id)
            cursor.execute(
                """
                SELECT h.residency_id, h.student_id,
                       CONCAT_WS(' ', u.first_name, u.last_name) AS resident_name,
                       r.dorm_id, h.room_id, r.room_number, h.place_id, p.place_number,
                       h.started_at, h.ended_at, h.start_reason, h.end_reason
                FROM residencies AS h
                JOIN students AS s ON s.student_id = h.student_id
                JOIN users AS u ON u.user_id = s.user_id
                JOIN rooms AS r ON r.room_id = h.room_id
                JOIN room_places AS p ON p.place_id = h.place_id
                WHERE h.student_id = %s AND (%s OR h.ended_at IS NULL)
                ORDER BY h.started_at DESC, h.residency_id DESC
                """,
                (student_id, history),
            )
        return cursor.fetchall()


def assign_residency(user_id, student_id, place_id, reason):
    reason = reason.strip()
    if not reason or len(reason) > 1000:
        raise ValueError("Причина поселення: заповніть поле (до 1000 символів)")
    with _transaction() as cursor:
        dorm_id = _admin_dorm_id(cursor, user_id)
        cursor.execute(
            """
            SELECT s.student_id, s.room_id, s.place_id
            FROM students AS s
            JOIN users AS u ON u.user_id = s.user_id
            WHERE s.student_id = %s AND u.dorm_id = %s
            FOR UPDATE OF s
            """,
            (student_id, dorm_id),
        )
        student = cursor.fetchone()
        if student is None:
            raise ValueError("Мешканця не знайдено у вашому гуртожитку")
        cursor.execute(
            """
            SELECT p.room_id, p.place_number, p.is_available, r.dorm_id,
                   r.capacity, r.is_available AS room_available
            FROM room_places AS p
            JOIN rooms AS r ON r.room_id = p.room_id
            WHERE p.place_id = %s
            FOR UPDATE OF r, p
            """,
            (place_id,),
        )
        place = cursor.fetchone()
        if place is None or place["dorm_id"] != dorm_id:
            raise ValueError("Місце не належить вашому гуртожитку")
        cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", (place["room_id"], place_id))
        if not place["room_available"] or not place["is_available"]:
            raise ValueError("Кімната або місце закриті для поселення")
        if place["place_number"] > place["capacity"]:
            raise ValueError("Місце розташоване за межами місткості кімнати")
        cursor.execute(
            "SELECT 1 FROM students WHERE place_id = %s AND student_id <> %s",
            (place_id, student_id),
        )
        if cursor.fetchone():
            raise ValueError("Це місце вже зайняте")
        if student["place_id"] == place_id:
            raise ValueError("Мешканець уже проживає на цьому місці")

        cursor.execute(
            """
            UPDATE residencies
            SET ended_at = CURRENT_TIMESTAMP, ended_by = %s,
                end_reason = 'Переселення'
            WHERE student_id = %s AND ended_at IS NULL
            """,
            (user_id, student_id),
        )
        cursor.execute(
            """
            INSERT INTO residencies
                (student_id, room_id, place_id, started_by, start_reason)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING residency_id
            """,
            (student_id, place["room_id"], place_id, user_id, reason),
        )
        residency_id = cursor.fetchone()["residency_id"]
        cursor.execute(
            "UPDATE students SET room_id = %s, place_id = %s WHERE student_id = %s",
            (place["room_id"], place_id, student_id),
        )
        return residency_id


def checkout_resident(user_id, student_id, reason):
    reason = reason.strip()
    if not reason or len(reason) > 1000:
        raise ValueError("Причина виселення: заповніть поле (до 1000 символів)")
    with _transaction() as cursor:
        dorm_id = _admin_dorm_id(cursor, user_id)
        cursor.execute(
            """
            SELECT s.student_id, s.place_id
            FROM students AS s
            JOIN users AS u ON u.user_id = s.user_id
            JOIN rooms AS r ON r.room_id = s.room_id
            WHERE s.student_id = %s AND r.dorm_id = %s
            FOR UPDATE OF s
            """,
            (student_id, dorm_id),
        )
        student = cursor.fetchone()
        if student is None or student["place_id"] is None:
            raise ValueError("Мешканця не знайдено або він не заселений")
        cursor.execute(
            """
            UPDATE residencies
            SET ended_at = CURRENT_TIMESTAMP, ended_by = %s, end_reason = %s
            WHERE student_id = %s AND ended_at IS NULL
            """,
            (user_id, reason, student_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Не знайдено активний запис про поселення")
        cursor.execute(
            "UPDATE students SET room_id = NULL, place_id = NULL WHERE student_id = %s",
            (student_id,),
        )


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

from contextlib import contextmanager
from contextvars import ContextVar

from peewee import JOIN, SQL, fn

from backend.database import connection, database, transaction
from backend.models import (
    Application,
    ApiSession,
    Dorm,
    DormAdmin,
    MaintenanceRequest,
    ParkingSlot,
    RequestCategory,
    RequestStatus,
    RequestStatusHistory,
    Residency,
    Room,
    RoomPlace,
    Student,
    User,
    Vacancy,
)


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
    with transaction():
        yield


def _actor():
    user_id = _current_user_id.get()
    if user_id is None:
        raise PermissionError("Увійдіть до акаунта")
    user = database.execute_sql(
        "SELECT user_id, status FROM users WHERE user_id = %s FOR SHARE",
        (user_id,),
    ).fetchone()
    if user is None or user[1] != "active":
        raise PermissionError("Акаунт не знайдений або неактивний")
    return {"user_id": user[0]}


def _assert_actor(user_id, message):
    actor = _actor()
    if actor["user_id"] != user_id:
        raise PermissionError(message)
    return actor


def _admin_dorm_id(user_id):
    _assert_actor(
        user_id,
        "Не можна виконувати цю дію від імені іншого користувача",
    )
    assignment = DormAdmin.get_or_none(DormAdmin.user_id == user_id)
    if assignment is None:
        raise PermissionError("Ця операція доступна лише адміністрації")
    return assignment.dorm_id


def _resident(user_id):
    _assert_actor(user_id, "Не можна переглядати дані іншого мешканця")
    student = Student.get_or_none(Student.user == user_id)
    if student is None:
        raise PermissionError("Ця операція доступна лише мешканцям")
    return student.student_id


def _user_dorm_id(user_id):
    _assert_actor(user_id, "Не можна переглядати дані іншого користувача")
    admin = DormAdmin.get_or_none(DormAdmin.user_id == user_id)
    if admin is not None:
        return admin.dorm_id

    user = User.get_by_id(user_id)
    if user.dorm_id is not None:
        return user.dorm_id

    student = (
        Student.select(Room.dorm.alias("dorm_id"))
        .join(Room, on=(Student.room == Room.room_id))
        .where(Student.user == user_id)
        .dicts()
        .first()
    )
    if student is None:
        raise PermissionError("Для акаунта не визначено гуртожиток")
    return student["dorm_id"]


def _dict_rows(query):
    return list(query.dicts())


def _first_dict(query):
    return query.dicts().first()


def _execute_dicts(query, params=()):
    cursor = database.execute_sql(query, params)
    columns = [column.name for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def login(first_name, last_name):
    first_name = first_name.strip()
    last_name = last_name.strip()
    if not first_name or not last_name:
        raise ValueError("Введіть ім’я та прізвище")
    if len(first_name) > 50 or len(last_name) > 50:
        raise ValueError("Ім’я та прізвище мають містити до 50 символів")

    with connection():
        users = _dict_rows(
            User.select(
                User.user_id,
                User.first_name,
                User.last_name,
                User.email,
                User.date_of_birth,
                User.registration_date,
                User.status,
                User.dorm.alias("dorm_id"),
            )
            .where(
                (fn.LOWER(User.first_name) == first_name.lower())
                & (fn.LOWER(User.last_name) == last_name.lower())
                & (User.status.cast("text") == "active")
            )
            .order_by(User.user_id)
            .limit(2)
        )
    if not users:
        raise ValueError("Користувача з таким ім’ям та прізвищем не знайдено")
    if len(users) > 1:
        raise ValueError(
            "Знайдено кілька акаунтів із цим ім’ям та прізвищем. "
            "Зверніться до адміністратора."
        )
    return users[0]


def create_api_session(token_hash, user_id, expires_at):
    with _transaction():
        user = (
            User.select()
            .where(User.user_id == user_id)
            .for_update()
            .first()
        )
        if user is None or user.status != "active":
            raise PermissionError("Обліковий запис неактивний або не знайдений")
        ApiSession.create(token_hash=token_hash, user=user_id, expires_at=expires_at)


def get_api_session_user(token_hash):
    with connection():
        session = (
            ApiSession.select(ApiSession.user.alias("user_id"))
            .join(User)
            .where(
                (ApiSession.token_hash == token_hash)
                & ApiSession.revoked_at.is_null(True)
                & (ApiSession.expires_at > fn.NOW())
                & (User.status.cast("text") == "active")
            )
            .dicts()
            .first()
        )
        return session["user_id"] if session else None


def revoke_api_session(token_hash):
    with connection():
        ApiSession.update(revoked_at=fn.NOW()).where(
            (ApiSession.token_hash == token_hash)
            & ApiSession.revoked_at.is_null(True)
        ).execute()


def get_user(user_id):
    with _transaction():
        actor = _assert_actor(
            user_id,
            "Не можна переглядати профіль іншого користувача",
        )
        return _first_dict(
            User.select(
                User.user_id,
                User.first_name,
                User.last_name,
                User.email,
                User.date_of_birth,
                User.registration_date,
                User.status,
                User.dorm.alias("dorm_id"),
            ).where(User.user_id == actor["user_id"])
        )


def is_dorm_admin(user_id):
    with _transaction():
        actor = _assert_actor(
            user_id,
            "Не можна перевіряти права іншого користувача",
        )
        return DormAdmin.select().where(DormAdmin.user_id == actor["user_id"]).exists()


def update_profile(user_id, first_name, last_name, email):
    first_name = first_name.strip()
    last_name = last_name.strip()
    email = email.strip()
    if not first_name or not last_name or not email:
        raise ValueError("Усі поля мають бути заповнені")
    if len(first_name) > 50 or len(last_name) > 50 or len(email) > 150:
        raise ValueError("Перевищено допустиму довжину поля")

    with _transaction():
        actor = _assert_actor(user_id, "Можна редагувати лише власний профіль")
        User.update(
            first_name=first_name,
            last_name=last_name,
            email=email,
        ).where(User.user_id == actor["user_id"]).execute()


def check_database_connection():
    with connection():
        return database.execute_sql("SELECT 1").fetchone()[0] == 1


def get_resident(user_id):
    with _transaction():
        student_id = _resident(user_id)
        return _first_dict(
            Student.select(
                Student.student_id,
                User.user_id,
                User.first_name,
                User.last_name,
                User.email,
                User.date_of_birth,
                Student.status.alias("student_status"),
                Student.enrollment_year,
                Student.room.alias("room_id"),
                Room.room_number,
                Student.place.alias("place_id"),
                RoomPlace.place_number,
            )
            .join(User)
            .switch(Student)
            .join(Room, JOIN.LEFT_OUTER)
            .switch(Student)
            .join(RoomPlace, JOIN.LEFT_OUTER)
            .where(Student.student_id == student_id)
        )


def get_residents(user_id, search=None, room_id=None, limit=50, offset=0):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        query = (
            Student.select(
                Student.student_id,
                User.user_id,
                User.first_name,
                User.last_name,
                User.email,
                User.date_of_birth,
                Student.status.alias("student_status"),
                Student.enrollment_year,
                Student.room.alias("room_id"),
                Room.room_number,
                Student.place.alias("place_id"),
                RoomPlace.place_number,
                fn.COUNT(Student.student_id).over().alias("total_count"),
            )
            .join(User)
            .switch(Student)
            .join(Room, JOIN.LEFT_OUTER)
            .switch(Student)
            .join(RoomPlace, JOIN.LEFT_OUTER)
            .where(User.dorm == dorm_id)
        )
        if room_id is not None:
            query = query.where(Student.room == room_id)
        if search:
            query = query.where(
                fn.CONCAT_WS(
                    " ", User.first_name, User.last_name, User.email
                ).ilike(f"%{search}%")
            )
        return _dict_rows(
            query.order_by(User.last_name, User.first_name, Student.student_id)
            .limit(limit)
            .offset(offset)
        )


def get_rooms(user_id, limit=50, offset=0):
    with _transaction():
        dorm_id = _user_dorm_id(user_id)
        paged_rooms = (
            Room.select(Room.room_id)
            .where(Room.dorm == dorm_id)
            .order_by(Room.room_number, Room.room_id)
            .limit(limit)
            .offset(offset)
        )
        rows = _dict_rows(
            Room.select(
                Room.room_id,
                Room.dorm.alias("dorm_id"),
                Room.room_number,
                Room.floor,
                Room.capacity,
                Room.is_available,
                RoomPlace.place_id,
                RoomPlace.place_number,
                RoomPlace.is_available.alias("place_available"),
                Student.student_id.is_null(False).alias("occupied"),
            )
            .join(
                RoomPlace,
                JOIN.LEFT_OUTER,
                on=(RoomPlace.room == Room.room_id),
            )
            .switch(RoomPlace)
            .join(
                Student,
                JOIN.LEFT_OUTER,
                on=(Student.place == RoomPlace.place_id),
            )
            .where(
                (Room.dorm == dorm_id)
                & Room.room_id.in_(paged_rooms)
            )
            .order_by(Room.room_number, Room.room_id, RoomPlace.place_number)
        )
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


def get_residency_place_candidates(user_id):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        return _dict_rows(
            RoomPlace.select(
                RoomPlace.place_id,
                RoomPlace.place_number,
                RoomPlace.is_available.alias("place_available"),
                Room.room_id,
                Room.room_number,
                Room.capacity,
                Room.is_available.alias("room_available"),
                Student.student_id.is_null(False).alias("occupied"),
            )
            .join(Room, on=(RoomPlace.room == Room.room_id))
            .switch(RoomPlace)
            .join(
                Student,
                JOIN.LEFT_OUTER,
                on=(Student.place == RoomPlace.place_id),
            )
            .where(Room.dorm == dorm_id)
            .order_by(Room.floor, Room.room_number, RoomPlace.place_number)
        )


def create_room(user_id, room_number, floor, capacity, is_available):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        room = Room.create(
            dorm=dorm_id,
            room_number=room_number,
            floor=floor,
            capacity=capacity,
            is_available=is_available,
        )
        RoomPlace.insert_many(
            [
                {"room": room.room_id, "place_number": number}
                for number in range(1, capacity + 1)
            ]
        ).execute()
        return room.room_id


def update_room(user_id, room_id, room_number, floor, capacity, is_available):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        room = (
            Room.select(Room.capacity)
            .where((Room.room_id == room_id) & (Room.dorm == dorm_id))
            .for_update()
            .first()
        )
        if room is None:
            raise ValueError("Кімнату не знайдено")

        previous_capacity = room.capacity
        if capacity < previous_capacity:
            used_places = RoomPlace.select(RoomPlace.place_id).where(
                (RoomPlace.room == room_id)
                & (RoomPlace.place_number > capacity)
                & (
                    fn.EXISTS(
                        Student.select(SQL("1")).where(
                            Student.place == RoomPlace.place_id
                        )
                    )
                    | fn.EXISTS(
                        Residency.select(SQL("1")).where(
                            Residency.place == RoomPlace.place_id
                        )
                    )
                )
            )
            if used_places.exists():
                raise ValueError(
                    "Не можна зменшити місткість: місця використовуються або є в історії"
                )

        Room.update(
            room_number=room_number,
            floor=floor,
            capacity=capacity,
            is_available=is_available,
        ).where((Room.room_id == room_id) & (Room.dorm == dorm_id)).execute()
        RoomPlace.update(is_available=False).where(
            (RoomPlace.room == room_id) & (RoomPlace.place_number > capacity)
        ).execute()
        if capacity > previous_capacity:
            RoomPlace.update(is_available=True).where(
                (RoomPlace.room == room_id)
                & (RoomPlace.place_number > previous_capacity)
                & (RoomPlace.place_number <= capacity)
            ).execute()


def delete_room(user_id, room_id):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        room = (
            Room.select(Room.room_id)
            .where((Room.room_id == room_id) & (Room.dorm == dorm_id))
            .for_update()
            .first()
        )
        if room is None:
            raise ValueError("Кімнату не знайдено")
        room_places = RoomPlace.select(RoomPlace.place_id).where(
            RoomPlace.room == room_id
        )
        residents = Student.select().where(
            (Student.room == room_id) | Student.place.in_(room_places)
        )
        if residents.exists():
            raise ValueError("Не можна видалити кімнату, у якій є мешканці")
        if Residency.select().where(Residency.room == room_id).exists():
            raise ValueError("Не можна видалити кімнату з історією поселень")
        if MaintenanceRequest.select().where(
            MaintenanceRequest.room == room_id
        ).exists():
            raise ValueError("Не можна видалити кімнату зі зверненнями")

        RoomPlace.delete().where(RoomPlace.room == room_id).execute()
        Room.delete().where(
            (Room.room_id == room_id) & (Room.dorm == dorm_id)
        ).execute()


def get_residencies(user_id, history=False, limit=50, offset=0):
    with _transaction():
        _assert_actor(
            user_id,
            "Не можна переглядати поселення іншого користувача",
        )
        admin = DormAdmin.get_or_none(DormAdmin.user_id == user_id)
        query = (
            Residency.select(
                Residency.residency_id,
                Residency.student.alias("student_id"),
                fn.CONCAT_WS(" ", User.first_name, User.last_name).alias(
                    "resident_name"
                ),
                Room.dorm.alias("dorm_id"),
                Residency.room.alias("room_id"),
                Room.room_number,
                Residency.place.alias("place_id"),
                RoomPlace.place_number,
                Residency.started_at,
                Residency.ended_at,
                Residency.start_reason,
                Residency.end_reason,
                fn.COUNT(Residency.residency_id).over().alias("total_count"),
            )
            .join(Student)
            .join(User)
            .switch(Residency)
            .join(Room)
            .switch(Residency)
            .join(RoomPlace)
        )
        if admin is not None:
            query = query.where(Room.dorm == admin.dorm_id)
        else:
            student_id = _resident(user_id)
            query = query.where(Residency.student == student_id)
        if not history:
            query = query.where(Residency.ended_at.is_null(True))
        return _dict_rows(
            query.order_by(Residency.started_at.desc(), Residency.residency_id.desc())
            .limit(limit)
            .offset(offset)
        )


def get_my_room(user_id):
    with _transaction():
        _assert_actor(user_id, "Не можна переглядати дані іншого користувача")
        student = _first_dict(
            Student.select(
                Student.student_id,
                Student.room.alias("room_id"),
                Student.place.alias("place_id"),
                RoomPlace.place_number,
                Room.room_number,
                Room.floor,
                Dorm.dorm_number,
                Dorm.address,
            )
            .join(
                RoomPlace,
                JOIN.LEFT_OUTER,
                on=(Student.place == RoomPlace.place_id),
            )
            .switch(Student)
            .join(Room, JOIN.LEFT_OUTER, on=(Student.room == Room.room_id))
            .switch(Room)
            .join(Dorm, JOIN.LEFT_OUTER, on=(Room.dorm == Dorm.dorm_id))
            .where(Student.user == user_id)
        )
        if student is None:
            return {"student": None, "room": None, "roommates": []}
        if student["room_id"] is None:
            return {"student": student, "room": None, "roommates": []}

        roommates = _dict_rows(
            Student.select(
                Student.student_id,
                User.user_id,
                User.first_name,
                User.last_name,
                User.email,
                Student.room.alias("room_id"),
                RoomPlace.place_number,
            )
            .join(User)
            .switch(Student)
            .join(
                RoomPlace,
                JOIN.LEFT_OUTER,
                on=(Student.place == RoomPlace.place_id),
            )
            .where(Student.room == student["room_id"])
            .order_by(User.last_name, User.first_name, Student.student_id)
        )
        room = {
            "room_id": student["room_id"],
            "room_number": student["room_number"],
            "floor": student["floor"],
            "dorm_number": student["dorm_number"],
            "address": student["address"],
        }
        return {"student": student, "room": room, "roommates": roommates}


def get_parking_slots(user_id, limit=50, offset=0):
    with _transaction():
        dorm_id = _user_dorm_id(user_id)
        return _dict_rows(
            ParkingSlot.select(
                ParkingSlot.parking_slot_id,
                ParkingSlot.dorm_id,
                ParkingSlot.user_id,
                ParkingSlot.slot_number,
                User.first_name,
                User.last_name,
                Dorm.dorm_number,
            )
            .join(Dorm, on=(ParkingSlot.dorm_id == Dorm.dorm_id))
            .switch(ParkingSlot)
            .join(
                User,
                JOIN.LEFT_OUTER,
                on=(ParkingSlot.user_id == User.user_id),
            )
            .where(ParkingSlot.dorm_id == dorm_id)
            .order_by(ParkingSlot.slot_number, ParkingSlot.parking_slot_id)
            .limit(limit)
            .offset(offset)
        )


def get_request_categories(user_id):
    with _transaction():
        _assert_actor(
            user_id,
            "Не можна переглядати дані іншого користувача",
        )
        return [
            row[0]
            for row in RequestCategory.select(RequestCategory.name)
            .order_by(RequestCategory.sort_order, RequestCategory.name)
            .tuples()
        ]


def get_request_statuses(user_id):
    with _transaction():
        _assert_actor(
            user_id,
            "Не можна переглядати дані іншого користувача",
        )
        return [
            row[0]
            for row in RequestStatus.select(RequestStatus.name)
            .order_by(RequestStatus.sort_order, RequestStatus.name)
            .tuples()
        ]


def get_requests(user_id, status="Усі", limit=50, offset=0):
    with _transaction():
        _assert_actor(user_id, "Не можна переглядати звернення іншого користувача")
        admin = DormAdmin.get_or_none(DormAdmin.user_id == user_id)
        query = (
            MaintenanceRequest.select(
                MaintenanceRequest.request_id,
                MaintenanceRequest.dorm.alias("dorm_id"),
                MaintenanceRequest.room.alias("room_id"),
                MaintenanceRequest.author.alias("author_id"),
                MaintenanceRequest.category.alias("category"),
                MaintenanceRequest.description,
                MaintenanceRequest.status.alias("status"),
                MaintenanceRequest.response,
                MaintenanceRequest.created_at,
                MaintenanceRequest.updated_at,
                Room.room_number,
                fn.CONCAT_WS(" ", User.first_name, User.last_name).alias(
                    "author_name"
                ),
                fn.COUNT(MaintenanceRequest.request_id).over().alias("total_count"),
            )
            .join(
                Room,
                JOIN.LEFT_OUTER,
                on=(MaintenanceRequest.room == Room.room_id),
            )
            .switch(MaintenanceRequest)
            .join(User, on=(MaintenanceRequest.author == User.user_id))
        )
        if admin is not None:
            query = query.where(
                (MaintenanceRequest.dorm == admin.dorm_id)
                | MaintenanceRequest.dorm.is_null(True)
            )
        else:
            query = query.where(MaintenanceRequest.author == user_id)
        if status != "Усі":
            query = query.where(MaintenanceRequest.status == status)
        rows = _dict_rows(
            query.order_by(
                MaintenanceRequest.created_at.desc(),
                MaintenanceRequest.request_id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        if rows:
            histories = _dict_rows(
                RequestStatusHistory.select(
                    RequestStatusHistory.history_id,
                    RequestStatusHistory.request.alias("request_id"),
                    RequestStatusHistory.changed_by.alias("changed_by"),
                    RequestStatusHistory.status.alias("status"),
                    RequestStatusHistory.response,
                    RequestStatusHistory.changed_at,
                    fn.CONCAT_WS(" ", User.first_name, User.last_name).alias(
                        "changed_by_name"
                    ),
                )
                .join(User)
                .where(
                    RequestStatusHistory.request.in_(
                        [row["request_id"] for row in rows]
                    )
                )
                .order_by(
                    RequestStatusHistory.changed_at,
                    RequestStatusHistory.history_id,
                )
            )
            history_by_request = {}
            for history_row in histories:
                history_by_request.setdefault(history_row["request_id"], []).append(
                    history_row
                )
            for row in rows:
                row["history"] = history_by_request.get(row["request_id"], [])
        return rows


def create_request(user_id, category, description):
    with _transaction():
        student_id = _resident(user_id)
        student = (
            Student.select(
                Student.room.alias("room_id"),
                Room.dorm.alias("dorm_id"),
            )
            .join(Room, JOIN.LEFT_OUTER, on=(Student.room == Room.room_id))
            .where(Student.student_id == student_id)
            .dicts()
            .first()
        )
        if student is None or student["room_id"] is None:
            raise ValueError("Щоб створити звернення, потрібно бути заселеним у кімнату")

        if RequestCategory.get_or_none(RequestCategory.name == category) is None:
            raise ValueError("Обрану категорію звернення не знайдено")

        initial_status = (
            RequestStatus.select(RequestStatus.name)
            .where(RequestStatus.is_initial)
            .first()
        )
        if initial_status is None:
            raise RuntimeError(
                "Не налаштовано початковий статус звернень. "
                "Запустіть seed_reference_data.py."
            )

        request = MaintenanceRequest.create(
            dorm=student["dorm_id"],
            room=student["room_id"],
            author=user_id,
            category=category,
            description=description,
            status=initial_status.name,
            response="",
            created_at=fn.NOW(),
            updated_at=fn.NOW(),
        )
        RequestStatusHistory.create(
            request=request.request_id,
            changed_by=user_id,
            status=initial_status.name,
            response="",
            changed_at=fn.NOW(),
        )
        return request.request_id


def delete_request(user_id, request_id):
    with _transaction():
        admin_dorm_id = _admin_dorm_id(user_id)
        request = (
            MaintenanceRequest.select()
            .where(MaintenanceRequest.request_id == request_id)
            .for_update()
            .first()
        )
        if request is None:
            raise ValueError("Звернення не знайдено")
        if request.dorm_id is not None and request.dorm_id != admin_dorm_id:
            raise PermissionError("Не можна видаляти звернення іншого гуртожитку")
        request.delete_instance()


def get_repeated_request_report(user_id):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        return _execute_dicts(
            """
            WITH request_stats AS (
                SELECT q.category,
                       r.floor,
                       COUNT(*)::int AS request_count,
                       COUNT(DISTINCT q.author_id)::int AS resident_count
                FROM maintenance_requests AS q
                JOIN rooms AS r
                  ON r.room_id = q.room_id
                 AND r.dorm_id = q.dorm_id
                JOIN users AS u ON u.user_id = q.author_id
                JOIN dorms AS d ON d.dorm_id = q.dorm_id
                WHERE q.dorm_id = %s
                GROUP BY q.category, r.floor
                HAVING COUNT(*) >= 2
            ),
            ranked_requests AS (
                SELECT request_stats.*,
                       RANK() OVER (
                           PARTITION BY category
                           ORDER BY request_count DESC, resident_count DESC
                       ) AS category_rank
                FROM request_stats
            )
            SELECT category, floor, request_count, resident_count, category_rank
            FROM ranked_requests
            ORDER BY request_count DESC, category, floor
            """,
            (dorm_id,),
        )


def get_admin_dorm(user_id):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        dorm = _first_dict(
            Dorm.select(Dorm.dorm_id, Dorm.dorm_number, Dorm.address).where(
                Dorm.dorm_id == dorm_id
            )
        )
        if dorm is None:
            raise RuntimeError("Гуртожиток адміністратора не знайдено")
        return dorm


def get_room_occupancy_report(user_id):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        return _execute_dicts(
            """
            SELECT d.dorm_number, r.room_id, r.room_number, r.floor, r.capacity,
                   COUNT(DISTINCT s.student_id)::int AS resident_count,
                   (r.capacity - COUNT(DISTINCT s.student_id))::int AS free_places
            FROM dorms AS d
            JOIN rooms AS r ON r.dorm_id = d.dorm_id
            LEFT JOIN students AS s ON s.room_id = r.room_id
            LEFT JOIN users AS u ON u.user_id = s.user_id
            WHERE d.dorm_id = %s AND r.capacity <= 4
            GROUP BY d.dorm_id, d.dorm_number,
                     r.room_id, r.room_number, r.floor, r.capacity
            HAVING COUNT(DISTINCT s.student_id) <= r.capacity
            ORDER BY r.floor, r.room_number, r.room_id
            """,
            (dorm_id,),
        )


def get_vacancy_application_report(user_id, limit=50, offset=0):
    with _transaction():
        _admin_dorm_id(user_id)
        return _execute_dicts(
            """
            SELECT v.vacancy_id, v.company_name, v.job_name,
                   COUNT(a.application_id)::int AS total_applications,
                   COUNT(DISTINCT a.student_id)::int AS applicant_count,
                   COUNT(*) FILTER (WHERE a.status = 'submitted')::int AS submitted_count,
                   COUNT(*) FILTER (WHERE a.status = 'accepted')::int AS accepted_count,
                   COUNT(*) FILTER (WHERE a.status = 'rejected')::int AS rejected_count,
                   COUNT(*) OVER()::int AS total_count
            FROM vacancies AS v
            LEFT JOIN applications AS a ON a.vacancy_id = v.vacancy_id
            GROUP BY v.vacancy_id, v.company_name, v.job_name
            ORDER BY total_applications DESC, v.company_name, v.job_name
            LIMIT %s OFFSET %s
            """,
            (limit, offset),
        )


def get_vacancies(user_id, limit=50, offset=0):
    with _transaction():
        _assert_actor(user_id, "Не можна переглядати вакансії іншого користувача")
        student = Student.get_or_none(Student.user == user_id)
        vacancies = _execute_dicts(
            """
            SELECT v.vacancy_id, v.company_name, v.job_name,
                   COUNT(*) OVER()::int AS total_count
            FROM vacancies AS v
            ORDER BY v.company_name, v.job_name, v.vacancy_id
            LIMIT %s OFFSET %s
            """,
            (limit, offset),
        )
        applications = {}
        if student is not None and vacancies:
            vacancy_ids = [v["vacancy_id"] for v in vacancies]
            applications = {
                row["vacancy_id"]: row["status"]
                for row in _execute_dicts(
                    """
                    SELECT application.vacancy AS vacancy_id, application.status
                    FROM applications AS application
                    WHERE application.student = %s AND application.vacancy = ANY(%s)
                    """,
                    (student.student_id, vacancy_ids),
                )
            }

        for vacancy in vacancies:
            vacancy["application_status"] = applications.get(vacancy["vacancy_id"])
            vacancy["can_apply"] = student is not None
        return vacancies


def apply_for_vacancy(user_id, vacancy_id):
    with _transaction():
        student_id = _resident(user_id)
        if Vacancy.get_or_none(Vacancy.vacancy_id == vacancy_id) is None:
            raise ValueError("Вакансію не знайдено")
        application = Application.create(
            student=student_id,
            vacancy=vacancy_id,
        )
        return application.application_id


def create_vacancy(user_id, company_name, job_name):
    company_name = company_name.strip()
    job_name = job_name.strip()
    if not company_name or len(company_name) > 100:
        raise ValueError("Назва компанії: заповніть поле (до 100 символів)")
    if not job_name or len(job_name) > 100:
        raise ValueError("Назва вакансії: заповніть поле (до 100 символів)")

    with _transaction():
        _admin_dorm_id(user_id)
        vacancy = Vacancy.create(
            company_name=company_name,
            job_name=job_name,
        )
        return vacancy.vacancy_id


def update_vacancy(user_id, vacancy_id, company_name=None, job_name=None):
    updates = {}
    if company_name is not None:
        updates["company_name"] = company_name
    if job_name is not None:
        updates["job_name"] = job_name
    if not updates:
        raise ValueError("Укажіть щонайменше одне поле для оновлення")

    with _transaction():
        _admin_dorm_id(user_id)
        vacancy = (
            Vacancy.select(Vacancy.vacancy_id)
            .where(Vacancy.vacancy_id == vacancy_id)
            .for_update()
            .first()
        )
        if vacancy is None:
            raise ValueError("Вакансію не знайдено")
        Vacancy.update(**updates).where(
            Vacancy.vacancy_id == vacancy_id
        ).execute()


def delete_vacancy(user_id, vacancy_id):
    with _transaction():
        _admin_dorm_id(user_id)
        vacancy = (
            Vacancy.select()
            .where(Vacancy.vacancy_id == vacancy_id)
            .for_update()
            .first()
        )
        if vacancy is None:
            raise ValueError("Вакансію не знайдено")
        vacancy.delete_instance()


def assign_residency(user_id, student_id, place_id, reason):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        student = (
            Student.select()
            .join(User)
            .where(
                (Student.student_id == student_id)
                & (User.dorm == dorm_id)
            )
            .for_update()
            .first()
        )
        if student is None:
            raise ValueError("Мешканця не знайдено у вашому гуртожитку")

        place = (
            RoomPlace.select(
                RoomPlace.place_id,
                RoomPlace.room.alias("room_id"),
                RoomPlace.place_number,
                RoomPlace.is_available.alias("place_available"),
                Room.room_number,
                Room.dorm.alias("dorm_id"),
                Room.capacity,
                Room.is_available.alias("room_available"),
            )
            .join(Room)
            .where(RoomPlace.place_id == place_id)
            .for_update()
            .dicts()
            .first()
        )
        if place is None or place["dorm_id"] != dorm_id:
            raise ValueError("Місце не належить вашому гуртожитку")

        database.execute_sql(
            "SELECT pg_advisory_xact_lock(%s, %s)",
            (place["room_id"], place_id),
        )
        if not place["room_available"] or not place["place_available"]:
            raise ValueError("Кімната або місце закриті для поселення")
        if place["place_number"] > place["capacity"]:
            raise ValueError("Місце розташоване за межами місткості кімнати")
        if Student.select().where(
            (Student.place == place_id) & (Student.student_id != student_id)
        ).exists():
            raise ValueError("Це місце вже зайняте")
        if student.place_id == place_id:
            raise ValueError("Мешканець уже проживає на цьому місці")

        Residency.update(
            ended_at=fn.NOW(),
            ended_by=user_id,
            end_reason="Переселення",
        ).where(
            (Residency.student == student_id)
            & Residency.ended_at.is_null(True)
        ).execute()
        residency = Residency.create(
            student=student_id,
            room=place["room_id"],
            place=place_id,
            started_by=user_id,
            start_reason=reason,
        )
        Student.update(room=place["room_id"], place=place_id).where(
            Student.student_id == student_id
        ).execute()
        return residency.residency_id


def checkout_resident(user_id, student_id, reason):
    with _transaction():
        dorm_id = _admin_dorm_id(user_id)
        student = (
            Student.select()
            .join(Room, on=(Student.room == Room.room_id))
            .where(
                (Student.student_id == student_id)
                & (Room.dorm == dorm_id)
            )
            .for_update()
            .first()
        )
        if student is None or student.place_id is None:
            raise ValueError("Мешканця не знайдено або він не заселений")

        ended = Residency.update(
            ended_at=fn.NOW(),
            ended_by=user_id,
            end_reason=reason,
        ).where(
            (Residency.student == student_id)
            & Residency.ended_at.is_null(True)
        ).execute()
        if ended != 1:
            raise ValueError("Не знайдено активний запис про поселення")
        Student.update(room=None, place=None).where(
            Student.student_id == student_id
        ).execute()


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

    with _transaction():
        database.execute_sql("LOCK TABLE dorm_admins IN EXCLUSIVE MODE")
        if DormAdmin.select().exists():
            raise ValueError(
                "Адміністратора вже налаштовано. Використайте наявний акаунт."
            )

        dorm = Dorm.get_or_none(Dorm.dorm_number == dorm_number)
        if dorm is None:
            dorm = Dorm.create(dorm_number=dorm_number, address=address)
        elif dorm.address != address:
            raise ValueError("Гуртожиток із цим номером уже має іншу адресу")

        user = User.create(
            first_name=first_name,
            last_name=last_name,
            email=email,
            dorm=dorm.dorm_id,
        )
        DormAdmin.create(user_id=user.user_id, dorm_id=dorm.dorm_id)
        return user.user_id

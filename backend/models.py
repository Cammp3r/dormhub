from peewee import (
    AutoField,
    BigAutoField,
    BooleanField,
    CharField,
    DateField,
    DateTimeField,
    DecimalField,
    ForeignKeyField,
    IntegerField,
    Model,
    TextField,
)

from backend.database import database


class BaseModel(Model):
    class Meta:
        database = database


class Dorm(BaseModel):
    dorm_id = AutoField()
    dorm_number = IntegerField(unique=True)
    address = CharField(max_length=150, unique=True)

    class Meta:
        table_name = "dorms"


class User(BaseModel):
    user_id = AutoField()
    first_name = CharField(max_length=50)
    last_name = CharField(max_length=50)
    email = CharField(max_length=150, unique=True)
    date_of_birth = DateField(null=True)
    registration_date = DateField(null=True)
    status = CharField(max_length=20)
    dorm = ForeignKeyField(
        Dorm, column_name="dorm_id", null=True, backref="users", lazy_load=False
    )

    class Meta:
        table_name = "users"


class Department(BaseModel):
    department_id = AutoField()
    department_name = CharField(max_length=100)

    class Meta:
        table_name = "departments"


class Room(BaseModel):
    room_id = AutoField()
    dorm = ForeignKeyField(Dorm, column_name="dorm_id", lazy_load=False)
    room_number = CharField(max_length=10)
    floor = IntegerField(null=True)
    capacity = IntegerField()
    is_available = BooleanField()

    class Meta:
        table_name = "rooms"


class RoomPlace(BaseModel):
    place_id = AutoField()
    room = ForeignKeyField(Room, column_name="room_id", lazy_load=False)
    place_number = IntegerField()
    is_available = BooleanField()

    class Meta:
        table_name = "room_places"


class Student(BaseModel):
    student_id = AutoField()
    enrollment_year = IntegerField(null=True)
    room = ForeignKeyField(Room, column_name="room_id", null=True, lazy_load=False)
    place = ForeignKeyField(
        RoomPlace, column_name="place_id", null=True, lazy_load=False
    )
    status = CharField(max_length=20)
    user = ForeignKeyField(
        User, column_name="user_id", unique=True, lazy_load=False
    )

    class Meta:
        table_name = "students"


class RoomChat(BaseModel):
    room_chat_id = AutoField()
    room = ForeignKeyField(Room, column_name="room_id", null=True, lazy_load=False)
    title = TextField()
    dorm = ForeignKeyField(Dorm, column_name="dorm_id", lazy_load=False)

    class Meta:
        table_name = "room_chats"


class RoomChatMember(BaseModel):
    room_chat = ForeignKeyField(
        RoomChat, column_name="room_chat_id", lazy_load=False
    )
    user = ForeignKeyField(User, column_name="user_id", lazy_load=False)
    added_by = ForeignKeyField(User, column_name="added_by", lazy_load=False)
    added_at = DateTimeField()

    class Meta:
        table_name = "room_chat_members"
        primary_key = False
        indexes = ((("room_chat", "user"), True),)


class RoomChatMessage(BaseModel):
    message_id = BigAutoField()
    room_chat = ForeignKeyField(
        RoomChat, column_name="room_chat_id", lazy_load=False
    )
    user = ForeignKeyField(User, column_name="user_id", lazy_load=False)
    message = TextField()
    sent_at = DateTimeField()

    class Meta:
        table_name = "room_chat_messages"


class DormAdmin(BaseModel):
    admin_id = AutoField()
    user_id = IntegerField(unique=True)
    dorm_id = IntegerField()

    class Meta:
        table_name = "dorm_admins"


class Residency(BaseModel):
    residency_id = BigAutoField()
    student = ForeignKeyField(Student, column_name="student_id", lazy_load=False)
    room = ForeignKeyField(Room, column_name="room_id", lazy_load=False)
    place = ForeignKeyField(RoomPlace, column_name="place_id", lazy_load=False)
    started_at = DateTimeField()
    ended_at = DateTimeField(null=True)
    started_by = ForeignKeyField(User, column_name="started_by", null=True, lazy_load=False)
    ended_by = ForeignKeyField(User, column_name="ended_by", null=True, lazy_load=False)
    start_reason = TextField()
    end_reason = TextField(null=True)

    class Meta:
        table_name = "residencies"


class AccountStatusHistory(BaseModel):
    history_id = BigAutoField()
    user = ForeignKeyField(User, column_name="user_id", lazy_load=False)
    changed_by = ForeignKeyField(User, column_name="changed_by", lazy_load=False)
    status = CharField(max_length=20)
    reason = TextField()
    changed_at = DateTimeField()

    class Meta:
        table_name = "account_status_history"


class Announcement(BaseModel):
    id = AutoField()
    dorm = ForeignKeyField(Dorm, column_name="dorm_id", lazy_load=False)
    author = ForeignKeyField(User, column_name="author_id", lazy_load=False)
    title = CharField(max_length=150)
    body = TextField()
    created_at = DateTimeField()

    class Meta:
        table_name = "announcements"


class RequestCategory(BaseModel):
    name = TextField(primary_key=True)
    sort_order = IntegerField()

    class Meta:
        table_name = "request_categories"


class RequestStatus(BaseModel):
    name = TextField(primary_key=True)
    sort_order = IntegerField()
    is_initial = BooleanField()

    class Meta:
        table_name = "request_statuses"


class MaintenanceRequest(BaseModel):
    request_id = AutoField()
    dorm = ForeignKeyField(Dorm, column_name="dorm_id", lazy_load=False)
    room = ForeignKeyField(Room, column_name="room_id", lazy_load=False)
    author = ForeignKeyField(User, column_name="author_id", lazy_load=False)
    category = ForeignKeyField(
        RequestCategory,
        field=RequestCategory.name,
        column_name="category",
        lazy_load=False,
    )
    description = TextField()
    status = ForeignKeyField(
        RequestStatus,
        field=RequestStatus.name,
        column_name="status",
        lazy_load=False,
    )
    response = TextField()
    created_at = DateTimeField()
    updated_at = DateTimeField()

    class Meta:
        table_name = "maintenance_requests"


class RequestStatusHistory(BaseModel):
    history_id = BigAutoField()
    request = ForeignKeyField(
        MaintenanceRequest, column_name="request_id", lazy_load=False
    )
    changed_by = ForeignKeyField(User, column_name="changed_by", lazy_load=False)
    status = ForeignKeyField(
        RequestStatus,
        field=RequestStatus.name,
        column_name="status",
        lazy_load=False,
    )
    response = TextField()
    changed_at = DateTimeField()

    class Meta:
        table_name = "request_status_history"


class ParkingSlot(BaseModel):
    parking_slot_id = AutoField()
    dorm_id = IntegerField()
    user_id = IntegerField(null=True, unique=True)
    slot_number = CharField(max_length=10)

    class Meta:
        table_name = "parking_slots"


class Course(BaseModel):
    course_id = AutoField()
    department = ForeignKeyField(
        Department, column_name="department_id", lazy_load=False
    )
    course_title = CharField(max_length=100)

    class Meta:
        table_name = "courses"


class Enrollment(BaseModel):
    enrollment_id = AutoField()
    student = ForeignKeyField(Student, column_name="student_id", lazy_load=False)
    course = ForeignKeyField(Course, column_name="course_id", lazy_load=False)
    enrollment_date = DateField(null=True)
    grade = DecimalField(null=True)

    class Meta:
        table_name = "enrollments"


class Vacancy(BaseModel):
    vacancy_id = AutoField()
    company_name = CharField(max_length=100)
    job_name = CharField(max_length=100)

    class Meta:
        table_name = "vacancies"


class Application(BaseModel):
    application_id = AutoField()
    student = ForeignKeyField(Student, column_name="student_id", lazy_load=False)
    vacancy = ForeignKeyField(Vacancy, column_name="vacancy_id", lazy_load=False)
    application_date = DateField(null=True)
    status = CharField(max_length=20)

    class Meta:
        table_name = "applications"


class ApiSession(BaseModel):
    token_hash = CharField(max_length=64, primary_key=True)
    user = ForeignKeyField(User, column_name="user_id", lazy_load=False)
    created_at = DateTimeField()
    expires_at = DateTimeField()
    revoked_at = DateTimeField(null=True)

    class Meta:
        table_name = "api_sessions"

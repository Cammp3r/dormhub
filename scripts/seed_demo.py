"""Демо-дані для презентацій і розробки (лише вигадані люди та організації).

    python scripts/seed_demo.py            # заповнити порожню базу
    python scripts/seed_demo.py --reset    # ОЧИСТИТИ всі дані та заповнити заново

Демо-акаунти (пароль для всіх - DEMO_PASSWORD нижче):
    olena.demo@gurtom.app      мешканка гуртожитку № 4
    maksym.demo@gurtom.app     абітурієнт без поселення
    komendant.demo@gurtom.app  комендантка гуртожитку № 4
    tekhnik.demo@gurtom.app    технік гуртожитку № 4
    admin.demo@gurtom.app      оператор платформи
"""
import argparse
import json
import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import database as db  # noqa: E402
from backend.common import KYIV, now_kyiv  # noqa: E402
from backend.security import hash_password  # noqa: E402
import migrate  # noqa: E402

DEMO_PASSWORD = "Gurtom2026"
rng = random.Random(2026)

FEMALE = ["Олена", "Анна", "Марія", "Софія", "Дарина", "Вікторія", "Юлія", "Катерина", "Ірина",
          "Аліна", "Тетяна", "Надія", "Христина", "Оксана", "Валерія", "Поліна", "Ярослава", "Анастасія"]
MALE = ["Максим", "Андрій", "Олександр", "Дмитро", "Іван", "Богдан", "Тарас", "Назар", "Артем",
        "Владислав", "Євген", "Роман", "Остап", "Микола", "Данило", "Ярослав", "Сергій", "Олег"]
SURNAMES = ["Шевченко", "Бондаренко", "Коваленко", "Ткаченко", "Кравчук", "Мельник", "Олійник",
            "Поліщук", "Гончаренко", "Савчук", "Литвиненко", "Марченко", "Руденко", "Мороз",
            "Лисенко", "Бойко", "Павленко", "Кравець", "Петренко", "Ковальчук", "Остапчук", "Даниленко",
            "Симоненко", "Гриценко", "Тимошенко", "Яковенко", "Карпенко", "Левченко", "Федорук",
            "Захарченко", "Андрусяк", "Головко", "Демчук", "Костенко", "Пономаренко", "Онищенко"]
HOME_CITIES = [("Харків", 480), ("Херсон", 550), ("Запоріжжя", 560), ("Миколаїв", 480),
               ("Суми", 330), ("Чернігів", 150), ("Полтава", 340), ("Житомир", 140),
               ("Вінниця", 270), ("Черкаси", 190), ("Біла Церква", 85), ("Ірпінь", 25),
               ("Краматорськ", 680), ("Покровськ", 650), ("Мелітополь", 700), ("Кропивницький", 300)]
FACULTIES = ["Інформатики та обчислювальної техніки", "Прикладної математики", "Економіки",
             "Біотехнології", "Журналістики", "Права", "Архітектури", "Електроніки"]

MAINTENANCE = [
    ("Сантехніка", "Протікає кран у душовій, вода капає цілу ніч.", "high"),
    ("Сантехніка", "Засмітився злив в умивальнику.", "normal"),
    ("Електрика", "Не працює розетка біля столу.", "normal"),
    ("Електрика", "Мерехтить лампа в коридорі біля кімнати.", "low"),
    ("Меблі", "Зламалася дверцята шафи, не зачиняється.", "low"),
    ("Меблі", "Тріснула рейка ліжка.", "normal"),
    ("Інтернет", "Wi-Fi дуже слабкий у кімнаті, постійно відключається.", "normal"),
    ("Опалення", "Холодна батарея вже третій день.", "high"),
    ("Двері та замки", "Заїдає замок вхідних дверей кімнати.", "high"),
    ("Прибирання", "На кухні поверху не вивезено сміття.", "normal"),
]

CHAT_PROPERTY = [
    "Всім привіт! Хтось знає, до котрої сьогодні працює пральня?",
    "До 22:00, але після 21:00 краще бронювати заздалегідь",
    "Дякую!",
    "Знайшла біля входу чорну парасольку, залишила у вахтерки",
    "Нагадую: у суботу толока, збір о 10:00 біля входу 🙌",
    "Хто йде на кіновечір у четвер? Можна свій попкорн?",
    "Можна, головне прибрати після себе 😄",
    "Генератор знову гуде, світла немає з 14:00",
    "В укритті сьогодні працював роутер, можна було навіть пару провести",
    "Хтось має зайвий подовжувач на тиждень?",
    "У мене є, 412 кімната, заходь",
]
CHAT_FLOOR = [
    "Сусіди з 3 поверху, хто залишив каструлю на плиті? 😅",
    "Ой, це моє, вибачте, вже забираю",
    "На кухні знову немає губок, скинемось?",
    "Я куплю сьогодні, потім розрахуємось",
    "Дякую! Також пропоную графік прибирання кухні, кину в оголошення",
    "Підтримую",
    "Хтось чув, коли полагодять душ у правому крилі?",
    "Комендантка казала, технік прийде завтра зранку",
]


def _user(first, last, email, **extra):
    columns = ["first_name", "last_name", "email", "password_hash", *extra.keys()]
    values = [first, last, email, PASSWORD_HASH, *extra.values()]
    return db.fetch_val(
        f"INSERT INTO users ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(values))}) "
        "RETURNING user_id",
        values,
    )


def _student(user_id, enrollment_year=None):
    return db.fetch_val(
        "INSERT INTO students (user_id, enrollment_year) VALUES (%s, %s) RETURNING student_id",
        (user_id, enrollment_year),
    )


def _settle(student_id, place_id, started_at, staff_id, source="native"):
    room_id = db.fetch_val("SELECT room_id FROM room_places WHERE place_id = %s", (place_id,))
    residency_id = db.fetch_val(
        """
        INSERT INTO residencies (student_id, room_id, place_id, started_at, started_by, start_reason, source)
        VALUES (%s, %s, %s, %s, %s, 'Поселення на навчальний рік', %s) RETURNING residency_id
        """,
        (student_id, room_id, place_id, started_at, staff_id, source),
    )
    db.execute("UPDATE students SET room_id = %s, place_id = %s WHERE student_id = %s",
               (room_id, place_id, student_id))
    return residency_id


def _ago(days=0, hours=0, minutes=0):
    return now_kyiv() - timedelta(days=days, hours=hours, minutes=minutes)


def reset():
    tables = db.fetch_all(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'schema_migrations'"
    )
    keep = {"request_categories", "emergency_contacts"}
    names = ", ".join(t["tablename"] for t in tables if t["tablename"] not in keep)
    db.execute(f"TRUNCATE {names} RESTART IDENTITY CASCADE")
    db.execute("DELETE FROM emergency_contacts WHERE property_id IS NOT NULL")


def create_rooms(property_id, plan):
    """plan: список (поверх, номер, місткість, room_type_id). Повертає place_id за поверхами."""
    places = []
    for floor, number, capacity, room_type_id in plan:
        room_id = db.fetch_val(
            "INSERT INTO rooms (property_id, room_number, floor, capacity, room_type_id) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING room_id",
            (property_id, number, floor, capacity, room_type_id),
        )
        for n in range(1, capacity + 1):
            place_id = db.fetch_val(
                "INSERT INTO room_places (room_id, place_number) VALUES (%s, %s) RETURNING place_id",
                (room_id, n),
            )
            places.append({"place_id": place_id, "room_id": room_id, "floor": floor, "room": number})
    return places


def room_type(property_id, name, kind, beds, area, price, description, amenities, order):
    return db.fetch_val(
        """
        INSERT INTO room_types (property_id, name, kind, beds_per_room, area_m2, price_month,
                                description, amenities, sort_order)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING room_type_id
        """,
        (property_id, name, kind, beds, area, price, description, amenities, order),
    )


def random_person(gender=None):
    gender = gender or rng.choice("fm")
    first = rng.choice(FEMALE if gender == "f" else MALE)
    return first, rng.choice(SURNAMES)


def seed():
    global PASSWORD_HASH
    PASSWORD_HASH = hash_password(DEMO_PASSWORD)
    today = now_kyiv().date()
    email_counter = iter(range(1, 10000))

    def email_for(first, last):
        return f"student{next(email_counter):03d}@example.com"

    # --- Організації, періоди -------------------------------------------------
    uni = db.fetch_val(
        "INSERT INTO organizations (kind, name, short_name, city) VALUES "
        "('university', 'Університет прикладних наук «Нова Хвиля»', 'УПН', 'Київ') RETURNING organization_id"
    )
    college = db.fetch_val(
        "INSERT INTO organizations (kind, name, short_name, city) VALUES "
        "('college', 'Фаховий коледж цифрових технологій «Горизонт»', 'Горизонт', 'Львів') "
        "RETURNING organization_id"
    )
    private = db.fetch_val(
        "INSERT INTO organizations (kind, name, short_name, city) VALUES "
        "('private', 'Студентські резиденції «Подвір''я»', 'Подвір''я', 'Київ') RETURNING organization_id"
    )
    for org in (uni, college, private):
        db.execute(
            "INSERT INTO academic_periods (organization_id, name, starts_on, ends_on) VALUES "
            "(%s, '2026/27 навчальний рік', '2026-09-01', '2027-06-30'), "
            "(%s, '2027/28 навчальний рік', '2027-09-01', '2028-06-30')",
            (org, org),
        )
    period_now = db.fetch_val(
        "SELECT period_id FROM academic_periods WHERE organization_id = %s AND name LIKE '2026/27%%'", (uni,))
    period_next = db.fetch_val(
        "SELECT period_id FROM academic_periods WHERE organization_id = %s AND name LIKE '2027/28%%'", (uni,))

    # --- Резиденції ---------------------------------------------------------------
    p1 = db.fetch_val(
        """
        INSERT INTO properties (organization_id, number, name, city, address, description, amenities,
            nearby_universities, rules, check_in_info, floors, contact_phone, contact_email, join_code,
            is_published, lat, lng, alert_region, alert_region_uid)
        VALUES (%s, 4, 'Гуртожиток № 4', 'Київ', 'вул. Політехнічна, 14', %s, %s, %s, %s, %s, 5,
                '+380 44 000 04 04', 'hurt4@example.com', 'GURTOM04', TRUE, 50.4490, 30.4570,
                'м. Київ', 31)
        RETURNING property_id
        """,
        (uni,
         "П'ятиповерховий гуртожиток за 7 хвилин пішки від головного корпусу. Кімнати блочного типу "
         "на 2 і 3 особи, кухні на кожному поверсі, пральня з бронюванням, навчальна кімната з "
         "генератором і Starlink. Укриття у підвалі сусіднього корпусу.",
         ["wifi", "laundry", "kitchen", "study_room", "shelter", "generator", "starlink", "security",
          "bike_parking"],
         ["УПН «Нова Хвиля»"],
         "1. Тиша з 23:00 до 07:00.\n2. Гості - з 08:00 до 22:00, ночівля лише за погодженням.\n"
         "3. Під час повітряної тривоги - пройдіть в укриття.\n4. Куріння заборонене на всій території.\n"
         "5. Прибирання кухні - за графіком поверху.",
         "Заселення щодня з 09:00 до 18:00 у кімнаті коменданта (1 поверх). Візьміть паспорт або "
         "ID-картку, довідку про зарахування, медичну довідку 086/о та 2 фото 3×4."),
    )
    p2 = db.fetch_val(
        """
        INSERT INTO properties (organization_id, number, name, city, address, description, amenities,
            nearby_universities, rules, check_in_info, floors, contact_phone, join_code, is_published,
            lat, lng, alert_region, alert_region_uid)
        VALUES (%s, 2, 'Гуртожиток коледжу «Горизонт»', 'Львів', 'вул. Городоцька, 210', %s, %s, %s,
                %s, %s, 4, '+380 32 000 22 22', 'HORYZONT', TRUE, 49.8290, 23.9650, 'Львівська область', 27)
        RETURNING property_id
        """,
        (college,
         "Затишний гуртожиток для студентів коледжу: кімнати на 3–4 особи, спортзал у підвалі, "
         "кухня та пральня на першому поверсі.",
         ["wifi", "laundry", "kitchen", "gym", "shelter", "security"],
         ["Коледж «Горизонт»"],
         "Тиша з 22:30. Гості до 21:00.",
         "Заселення з 25 серпня, кімната вихователя."),
    )
    p3 = db.fetch_val(
        """
        INSERT INTO properties (organization_id, name, city, address, description, amenities,
            nearby_universities, rules, check_in_info, floors, contact_phone, contact_email, join_code,
            is_published, lat, lng, alert_region, alert_region_uid, overnight_guest_limit)
        VALUES (%s, 'Резиденція «Подільська»', 'Київ', 'вул. Хорива, 31', %s, %s, %s, %s, %s, 7,
                '+380 44 000 77 77', 'hello@example.com', 'PODILSKA', TRUE, 50.4660, 30.5150,
                'м. Київ', 31, 6)
        RETURNING property_id
        """,
        (private,
         "Сучасна приватна резиденція на Подолі: студії та кімнати з власною ванною, коворкінг, "
         "спортзал, власне укриття з автономним живленням. Комунальні послуги включено в ціну.",
         ["wifi", "laundry", "kitchen", "study_room", "gym", "shelter", "generator", "starlink",
          "security", "cctv", "elevator", "cleaning", "bedding", "accessible"],
         ["Будь-який ЗВО Києва"],
         "Тиша з 23:00. Гості - цілодобово з реєстрацією, до 6 ночівель на місяць.",
         "Заселення 24/7 на ресепшені. Онлайн-договір і акт стану кімнати - у застосунку."),
    )
    for pid in (p1, p2, p3):
        db.execute("INSERT INTO building_status (property_id) VALUES (%s)", (pid,))

    # Типи кімнат і кімнати
    t_block2 = room_type(p1, "Блок 2+3: двомісна кімната", "block", 2, 12.5, 1350,
                         "Кімната на двох у блоці з власним санвузлом і душем на 5 осіб.",
                         ["desk", "wardrobe", "fridge"], 1)
    t_block3 = room_type(p1, "Блок 2+3: тримісна кімната", "block", 3, 16.0, 1100,
                         "Кімната на трьох у блоці зі спільним санвузлом.", ["desk", "wardrobe"], 2)
    t_access = room_type(p1, "Кімната з адаптованим доступом", "accessible", 1, 14.0, 1100,
                         "Перший поверх, широкі двері, адаптований санвузол.", ["desk", "accessible"], 3)
    plan1 = []
    for floor in range(1, 6):
        for n in range(1, 11):
            number = f"{floor}{n:02d}"
            if floor == 1 and n == 1:
                plan1.append((floor, number, 1, t_access))
            elif n % 5 in (1, 2):
                plan1.append((floor, number, 2, t_block2))
            else:
                plan1.append((floor, number, 3, t_block3))
    places1 = create_rooms(p1, plan1)

    t_h3 = room_type(p2, "Тримісна кімната", "shared", 3, 18.0, 850, "Кімната на трьох, душ на поверсі.",
                     ["desk", "wardrobe"], 1)
    t_h4 = room_type(p2, "Чотиримісна кімната", "shared", 4, 22.0, 700, "Кімната на чотирьох.",
                     ["desk", "wardrobe"], 2)
    plan2 = [(f, f"{f}{n:02d}", 3 if n % 2 else 4, t_h3 if n % 2 else t_h4)
             for f in range(1, 5) for n in range(1, 7)]
    places2 = create_rooms(p2, plan2)

    t_ens = room_type(p3, "Кімната з власною ванною", "ensuite", 1, 15.0, 9800,
                      "Власна ванна кімната, спільна кухня на 6 осіб, комунальні включено.",
                      ["desk", "wardrobe", "private_bathroom", "bills_included"], 1)
    t_studio = room_type(p3, "Студія", "studio", 1, 24.0, 15500,
                         "Власна кухня й ванна, двоспальне ліжко, робоча зона.",
                         ["desk", "wardrobe", "private_bathroom", "own_kitchen", "bills_included"], 2)
    t_twin = room_type(p3, "Двомісна студія", "studio", 2, 28.0, 8900,
                       "Студія на двох друзів: два ліжка, кухня, ванна. Ціна за одне місце.",
                       ["desk", "private_bathroom", "own_kitchen", "bills_included"], 3)
    plan3 = []
    for floor in range(2, 8):
        for n in range(1, 7):
            kind = [t_ens, t_ens, t_ens, t_studio, t_twin, t_ens][n - 1]
            plan3.append((floor, f"{floor}{n:02d}", 2 if kind == t_twin else 1, kind))
    places3 = create_rooms(p3, plan3)

    # --- Персонал ---------------------------------------------------------------
    admin = _user("Ігор", "Демченко", "admin.demo@gurtom.app")
    db.execute("INSERT INTO role_assignments (user_id, role) VALUES (%s, 'superadmin')", (admin,))
    warden = _user("Галина", "Петренко", "komendant.demo@gurtom.app", phone="+380 67 000 04 04")
    db.execute("INSERT INTO role_assignments (user_id, role, property_id) VALUES (%s, 'staff', %s)",
               (warden, p1))
    tech = _user("Василь", "Гуменюк", "tekhnik.demo@gurtom.app", phone="+380 67 000 04 05")
    tech2 = _user("Петро", "Кузьмич", "tekhnik2@example.com")
    for t in (tech, tech2):
        db.execute("INSERT INTO role_assignments (user_id, role, property_id) VALUES (%s, 'technician', %s)",
                   (t, p1))
    warden2 = _user("Ольга", "Ничипорук", "vykhovatel@example.com")
    db.execute("INSERT INTO role_assignments (user_id, role, property_id) VALUES (%s, 'staff', %s)",
               (warden2, p2))
    manager3 = _user("Марина", "Рибак", "reception@example.com")
    db.execute("INSERT INTO role_assignments (user_id, role, property_id) VALUES (%s, 'staff', %s)",
               (manager3, p3))
    uni_admin = _user("Леонід", "Студмістечко", "studmisto@example.com")
    db.execute("INSERT INTO role_assignments (user_id, role, organization_id) VALUES (%s, 'org_admin', %s)",
               (uni_admin, uni))

    # --- Мешканці ----------------------------------------------------------------
    olena = _user("Олена", "Коваленко", "olena.demo@gurtom.app", phone="+380 93 000 11 22",
                  university="УПН «Нова Хвиля»", faculty="Інформатики та обчислювальної техніки",
                  study_year=2, home_city="Харків", emergency_contact_name="Ірина Коваленко (мама)",
                  emergency_contact_phone="+380 50 000 33 44")
    olena_student = _student(olena, 2025)
    olena_place = next(p for p in places1 if p["room"] == "307")
    olena_res = _settle(olena_student, olena_place["place_id"], _ago(days=110), warden, "application")

    residents = {p1: [olena], p2: [], p3: []}
    resident_floor = {olena: 3}
    for place_list, pid, fill in ((places1, p1, 0.86), (places2, p2, 0.8), (places3, p3, 0.7)):
        for place in place_list:
            if place["place_id"] == olena_place["place_id"] or rng.random() > fill:
                continue
            if place_list is places1 and place["room"] in ("105", "207", "304", "409"):
                continue  # вільні місця для демонстрації заявок
            first, last = random_person()
            city, _ = rng.choice(HOME_CITIES)
            uid = _user(first, last, email_for(first, last), phone=f"+380 9{rng.randint(1, 9)} "
                        f"{rng.randint(100, 999)} {rng.randint(10, 99)} {rng.randint(10, 99)}",
                        university=("УПН «Нова Хвиля»" if pid == p1 else "Коледж «Горизонт»" if pid == p2
                                    else rng.choice(["КНУ", "КПІ", "НаУКМА", "КНЕУ"])),
                        faculty=rng.choice(FACULTIES), study_year=rng.randint(1, 5), home_city=city)
            sid = _student(uid, 2026 - rng.randint(0, 4))
            _settle(sid, place["place_id"], _ago(days=rng.randint(60, 400)), warden, "native")
            residents[pid].append(uid)
            resident_floor[uid] = place["floor"]

    # Абітурієнт для демонстрації подання заявки
    maksym = _user("Максим", "Бондаренко", "maksym.demo@gurtom.app", phone="+380 66 000 55 66",
                   university="УПН «Нова Хвиля»", faculty="Прикладної математики", study_year=1,
                   home_city="Херсон")
    _student(maksym)

    # Черга заявок на наступний період (з пільгами)
    free1 = db.fetch_all(
        """
        SELECT rp.place_id, r.room_type_id FROM room_places rp JOIN rooms r ON r.room_id = rp.room_id
        WHERE r.property_id = %s AND NOT EXISTS (SELECT 1 FROM students s WHERE s.place_id = rp.place_id)
        ORDER BY r.floor, r.room_number, rp.place_number
        """,
        (p1,),
    )
    benefit_options = [["idp"], ["idp", "low_income"], [], [], ["orphan"], ["disability"], [],
                       ["veteran_family"], ["large_family"], [], ["idp"], []]
    statuses = ["submitted"] * 9 + ["offered", "offered", "signed"]
    for i, benefits in enumerate(benefit_options):
        gender = "f" if i % 2 else "m"
        first, last = random_person(gender)
        city, km = rng.choice(HOME_CITIES)
        uid = _user(first, last, email_for(first, last), study_year=1 if i % 3 else 2,
                    university="УПН «Нова Хвиля»", home_city=city)
        _student(uid)
        status = statuses[i]
        offered_place = free1[i]["place_id"] if status != "submitted" else None
        app_id = db.fetch_val(
            """
            INSERT INTO housing_applications (user_id, property_id, room_type_id, period_id, status,
                benefits, benefits_verified, home_city, distance_km, message, offered_place_id,
                offer_expires_at, decided_by, decided_at, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING application_id
            """,
            (uid, p1, rng.choice([t_block2, t_block3, None]), period_now if i < 6 else period_next,
             status, benefits, bool(benefits) and i % 4 == 0, city, km,
             rng.choice(["", "Хочу жити з другом з мого курсу, якщо можливо.",
                         "Родина виїхала з окупованої території, житла в Києві немає."]),
             offered_place, (now_kyiv() + timedelta(hours=40)) if status == "offered" else None,
             warden if offered_place else None, _ago(days=1) if offered_place else None,
             _ago(days=rng.randint(1, 20))),
        )
        if status == "signed":
            db.execute(
                """
                INSERT INTO contracts (application_id, user_id, property_id, place_id, number, starts_on,
                                       ends_on, price_month, body, status, signed_at, signed_name)
                VALUES (%s, %s, %s, %s, %s, %s, '2027-06-30', 1350, %s, 'signed', %s, %s)
                """,
                (app_id, uid, p1, offered_place, f"2026-004-{app_id:05d}", today,
                 "ДОГОВІР НАЙМУ ЖИТЛОВОГО ПРИМІЩЕННЯ (демо)", _ago(hours=5), f"{first} {last}"),
            )

    # Запит «я тут живу» на підтвердження
    first, last = random_person("f")
    claimant = _user(first, last, email_for(first, last))
    _student(claimant)
    db.execute("INSERT INTO residency_claims (user_id, property_id, room_number, note) "
               "VALUES (%s, %s, '207', 'Поселили в серпні за паперовою заявою')", (claimant, p1))

    # --- Безпека --------------------------------------------------------------
    for pid, shelters in (
        (p1, [("Укриття корпусу № 2 (підвал)", "вул. Політехнічна, 16", 350, 3, True, True, True),
              ("Станція метро «Політехнічний інститут»", "просп. Берестейський, 35", 2000, 9, True, True, False)]),
        (p2, [("Підвал гуртожитку", "вул. Городоцька, 210", 120, 1, True, False, False)]),
        (p3, [("Власне укриття резиденції (-1 поверх)", "вул. Хорива, 31", 150, 1, True, True, True),
              ("Станція метро «Контрактова площа»", "Контрактова площа", 1500, 6, True, True, False)]),
    ):
        for name, address, cap, minutes, power, water, internet in shelters:
            db.execute(
                """
                INSERT INTO shelters (property_id, name, address, capacity, walk_minutes, has_power,
                                      has_water, has_internet, is_accessible, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (pid, name, address, cap, minutes, power, water, internet, minutes > 5,
                 "Лавки, вода, аптечка. Вхід з боку двору." if minutes < 5 else ""),
            )
    db.execute(
        "UPDATE building_status SET power = 'generator', note = 'Відключення за графіком до 18:00, "
        "генератор живить коридори, кухні й навчальну кімнату', updated_by = %s, updated_at = %s "
        "WHERE property_id = %s",
        (warden, _ago(hours=2), p1),
    )
    for pid, phone in ((p1, "+380 67 000 04 04"), (p2, "+380 32 000 22 22"), (p3, "+380 44 000 77 77")):
        db.execute(
            "INSERT INTO emergency_contacts (property_id, kind, title, phone, description, sort_order) "
            "VALUES (%s, 'staff', 'Черговий / комендант', %s, 'Цілодобово', 0), "
            "(%s, 'support', 'Психологічна служба університету', '+380 44 000 12 34', 'Пн–Пт 9:00–18:00', 11)",
            (pid, phone, pid),
        )

    # --- Оголошення -------------------------------------------------------------
    announcements = [
        ("Планове відключення гарячої води", "Шановні мешканці! 23 грудня з 09:00 до 17:00 у гуртожитку "
         "не буде гарячої води через ремонт теплопункту. Просимо запастися водою заздалегідь.",
         "important", True, True, None, 1),
        ("Графік відключень світла на тиждень", "Наш будинок у групі 3.2. Під час відключень генератор "
         "живить коридори, кухні та навчальну кімнату (1 поверх). Заряджайте пристрої там.",
         "normal", False, True, None, 2),
        ("Толока в суботу", "Запрошуємо всіх на толоку у суботу о 10:00: прибираємо територію та "
         "висаджуємо кущі біля входу. Рукавички й чай - від студради.", "normal", False, False, None, 4),
        ("Перевірка пожежної сигналізації", "У четвер з 11:00 до 13:00 перевіряють пожежну сигналізацію. "
         "Можливе короткочасне спрацювання сирени.", "important", True, False, None, 6),
        ("Кухня 3 поверху: графік прибирання", "Складено графік чергувань на кухні 3 поверху, "
         "його закріплено на дверях. Дякуємо за чистоту!", "normal", False, False, 3, 8),
    ]
    ann_ids = []
    for title, body, prio, ack, pinned, floor, days in announcements:
        ann_ids.append(db.fetch_val(
            "INSERT INTO announcements (property_id, floor, title, body, priority, requires_ack, pinned, "
            "author_id, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING announcement_id",
            (p1, floor, title, body, prio, ack, pinned, warden, _ago(days=days)),
        ))
    for uid in residents[p1][1:]:
        for idx, ann in enumerate(ann_ids):
            if rng.random() < 0.75:
                acked = announcements[idx][3] and rng.random() < 0.8
                db.execute(
                    "INSERT INTO announcement_reads (announcement_id, user_id, read_at, acknowledged_at) "
                    "VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    (ann, uid, _ago(days=announcements[idx][6] - 1),
                     _ago(days=announcements[idx][6] - 1) if acked else None),
                )

    # --- Чати ----------------------------------------------------------------------
    ch_all = db.fetch_val("INSERT INTO channels (property_id, kind, name) VALUES (%s, 'property', "
                          "'Уся резиденція') RETURNING channel_id", (p1,))
    ch_floor = db.fetch_val("INSERT INTO channels (property_id, kind, floor, name) VALUES (%s, 'floor', 3, "
                            "'3 поверх') RETURNING channel_id", (p1,))
    floor3 = [u for u in residents[p1] if resident_floor.get(u) == 3 and u != olena]
    for channel, lines, pool in ((ch_all, CHAT_PROPERTY, residents[p1][1:]), (ch_floor, CHAT_FLOOR, floor3)):
        for i, line in enumerate(lines):
            author = warden if "Нагадую" in line else rng.choice(pool)
            db.execute("INSERT INTO messages (channel_id, author_id, body, created_at) VALUES (%s, %s, %s, %s)",
                       (channel, author, line, _ago(hours=(len(lines) - i) * 3)))
    db.execute("INSERT INTO messages (channel_id, author_id, body, created_at) VALUES (%s, %s, %s, %s)",
               (ch_floor, olena, "Я за графік, давайте з понеділка 🙂", _ago(hours=1)))

    # --- Ремонтні звернення --------------------------------------------------------
    states = ["new", "new", "assigned", "in_progress", "in_progress", "resolved", "closed", "closed",
              "closed", "closed", "closed", "cancelled"]
    room_of = {r["user_id"]: r["room_id"] for r in db.fetch_all(
        "SELECT user_id, room_id FROM students WHERE room_id IS NOT NULL")}
    for i in range(44):
        author = olena if i in (0, 1) else rng.choice(residents[p1])
        category, text, prio = MAINTENANCE[i % len(MAINTENANCE)]
        state = ("in_progress" if i == 0 else "resolved") if author == olena else rng.choice(states)
        created = _ago(days=rng.randint(0, 85), hours=rng.randint(0, 20))
        if author == olena:
            created = _ago(days=2 if i == 0 else 6)
        assignee = rng.choice([tech, tech2]) if state != "new" else None
        resolved = created + timedelta(hours=rng.randint(3, 72)) if state in ("resolved", "closed") else None
        rid = db.fetch_val(
            """
            INSERT INTO maintenance_requests (property_id, room_id, author_id, category, description,
                state, priority, location, permission_to_enter, assigned_to, resolved_at, rating,
                created_at, updated_at, response)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'room', %s, %s, %s, %s, %s, %s, %s) RETURNING request_id
            """,
            (p1, room_of.get(author), author, category, text, state, prio, rng.random() < 0.5, assignee,
             resolved, rng.choice([4, 5, 5, 3]) if state == "closed" else None, created,
             resolved or created, "Замінено картридж змішувача" if state in ("resolved", "closed") else ""),
        )
        history = [("new", created, author, "")]
        if assignee:
            history.append(("assigned", created + timedelta(hours=1), warden, ""))
        if state in ("in_progress", "resolved", "closed"):
            history.append(("in_progress", created + timedelta(hours=2), assignee, "Беру в роботу"))
        if resolved:
            history.append(("resolved", resolved, assignee, "Виконано"))
        if state == "closed":
            history.append(("closed", resolved + timedelta(hours=5), author, "Дякую!"))
        if state == "cancelled":
            history.append(("cancelled", created + timedelta(hours=3), author, "Скасовано автором"))
        for st, at, who, comment in history:
            db.execute("INSERT INTO request_status_history (request_id, changed_by, state, response, changed_at) "
                       "VALUES (%s, %s, %s, %s, %s)", (rid, who, st, comment, at))

    # --- Посилки ---------------------------------------------------------------------
    carriers = ["nova_poshta"] * 6 + ["ukrposhta", "meest"]
    for i in range(30):
        recipient = olena if i == 0 else rng.choice(residents[p1])
        collected = i > 9
        received = _ago(hours=3) if i == 0 else _ago(days=rng.randint(0, 20), hours=rng.randint(0, 10))
        db.execute(
            """
            INSERT INTO parcels (property_id, recipient_id, carrier, tracking_number, pickup_code, status,
                                 received_by, received_at, handed_by, collected_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (p1, recipient, rng.choice(carriers), f"2045{rng.randint(10**9, 10**10 - 1)}",
             f"{rng.randint(0, 9999):04d}", "collected" if collected else "awaiting", warden, received,
             warden if collected else None, received + timedelta(hours=rng.randint(1, 30)) if collected else None),
        )

    # --- Приміщення та бронювання --------------------------------------------------
    facilities = []
    for pid, items in (
        (p1, [("Пральна машина № 1", "laundry", 1, 90), ("Пральна машина № 2", "laundry", 1, 90),
              ("Сушильна машина", "dryer", 1, 60), ("Навчальна кімната", "study_room", 1, 120),
              ("Кухня 3 поверху", "kitchen", 3, 60)]),
        (p2, [("Пральня", "laundry", 1, 90), ("Спортзал", "gym", 0, 60)]),
        (p3, [("Пральня", "laundry", -1, 60), ("Коворкінг: переговорна", "study_room", 1, 60),
              ("Спортзал", "gym", -1, 60)]),
    ):
        for name, kind, floor, minutes in items:
            facilities.append((pid, kind, db.fetch_val(
                "INSERT INTO facilities (property_id, name, kind, floor, slot_minutes, opens_at, closes_at) "
                "VALUES (%s, %s, %s, %s, %s, '08:00', '23:00') RETURNING facility_id",
                (pid, name, kind, floor, minutes))))
    for pid, kind, fid in facilities:
        if pid != p1:
            continue
        minutes = db.fetch_val("SELECT slot_minutes FROM facilities WHERE facility_id = %s", (fid,))
        for day_offset in range(0, 3):
            day = today + timedelta(days=day_offset)
            start = datetime.combine(day, time(8, 0), tzinfo=KYIV)
            while start + timedelta(minutes=minutes) <= datetime.combine(day, time(23, 0), tzinfo=KYIV):
                if start > now_kyiv() and rng.random() < 0.35:
                    user = rng.choice(residents[p1][1:])
                    db.execute(
                        "INSERT INTO facility_bookings (facility_id, user_id, starts_at, ends_at) "
                        "VALUES (%s, %s, %s, %s)",
                        (fid, user, start, start + timedelta(minutes=minutes)),
                    )
                start += timedelta(minutes=minutes)

    # --- Гості ----------------------------------------------------------------------------
    for i in range(8):
        host = rng.choice(residents[p1][1:])
        first, last = random_person()
        start = datetime.combine(today, time(rng.randint(10, 18), 0), tzinfo=KYIV)
        overnight = i == 0
        db.execute(
            """
            INSERT INTO guest_visits (property_id, host_id, guest_name, guest_phone, starts_at, ends_at,
                                      overnight, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (p1, host, f"{first} {last}", "+380 50 000 00 00", start,
             start + (timedelta(hours=20) if overnight else timedelta(hours=2)), overnight,
             "pending" if overnight else rng.choice(["approved", "checked_in", "checked_out"])),
        )

    # --- Події -------------------------------------------------------------------------------
    for title, desc, loc, days, hour, cap in (
        ("Кіновечір: українське кіно", "Дивимося «Памфір». Попкорн від студради.", "Навчальна кімната, 1 поверх",
         2, 19, 30),
        ("Турнір з настільного тенісу", "Реєструйтеся парами або поодинці, призи для переможців.",
         "Хол 2 поверху", 5, 17, 24),
        ("Толока: прибираємо територію", "Рукавички та чай - від студради.", "Біля входу", 1, 10, None),
        ("Зустріч зі студмістечком", "Питання щодо поселення на наступний рік, пільг і ремонтів.",
         "Актова зала головного корпусу", 9, 16, 80),
    ):
        eid = db.fetch_val(
            "INSERT INTO events (property_id, title, description, location, starts_at, ends_at, capacity, "
            "created_by) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING event_id",
            (p1, title, desc, loc, datetime.combine(today + timedelta(days=days), time(hour), tzinfo=KYIV),
             datetime.combine(today + timedelta(days=days), time(hour + 2), tzinfo=KYIV), cap, warden),
        )
        for uid in rng.sample(residents[p1][1:], k=min(len(residents[p1]) - 1, rng.randint(5, 18))):
            db.execute("INSERT INTO event_rsvps (event_id, user_id) VALUES (%s, %s)", (eid, uid))

    # --- Барахолка ------------------------------------------------------------------------
    for kind, title, desc, price in (
        ("give", "Віддам підручники з вищої математики", "Демидович і конспекти лекцій за 1 курс.", None),
        ("sell", "Електрочайник Philips", "Працює ідеально, переїжджаю.", 350),
        ("sell", "Настільна лампа з акумулятором", "Тримає 6 годин - рятує під час відключень.", 600),
        ("want", "Шукаю павербанк на тиждень", "Можу заплатити або обміняти на шоколадку 🙂", None),
        ("give", "Віддам вазон монстери", "Велика, потребує нового господаря.", None),
        ("sell", "Велосипед міський", "26 дюймів, з замком.", 4200),
        ("want", "Шукаю сусіда на пробіжки зранку", "Тричі на тиждень о 7:00, парк поруч.", None),
    ):
        author = rng.choice(residents[p1][1:])
        db.execute(
            "INSERT INTO market_items (property_id, author_id, kind, title, description, price, contact, "
            "created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (p1, author, kind, title, desc, price, "Telegram або пишіть у чат поверху",
             _ago(days=rng.randint(0, 12))),
        )

    # --- Акт стану кімнати Олени та сповіщення ------------------------------------------
    db.execute(
        "INSERT INTO condition_reports (residency_id, items, notes, submitted_by, submitted_at) "
        "VALUES (%s, %s::jsonb, %s, %s, %s)",
        (olena_res, json.dumps([
            {"item": "Ліжко та матрац", "state": "ok", "note": ""},
            {"item": "Шафа", "state": "issue", "note": "Подряпина на дверцятах"},
            {"item": "Вікна", "state": "ok", "note": ""},
        ], ensure_ascii=False), "Загалом усе добре", olena, _ago(days=105)),
    )
    for kind, title, body, link, hours in (
        ("parcel", "На вас чекає посилка", "Нова Пошта. Код видачі у розділі «Посилки».", "/parcels", 3),
        ("maintenance", "Звернення «Сантехніка»", "У роботі: технік прийде завтра до 12:00", "/maintenance", 20),
        ("announcement", "Планове відключення гарячої води", "23 грудня з 09:00 до 17:00", "/announcements", 26),
    ):
        db.execute("INSERT INTO notifications (user_id, kind, title, body, link, created_at) "
                   "VALUES (%s, %s, %s, %s, %s, %s)", (olena, kind, title, body, link, _ago(hours=hours)))

    stats = db.fetch_one(
        "SELECT (SELECT count(*) FROM users) AS users, (SELECT count(*) FROM students WHERE place_id IS NOT NULL)"
        " AS residents, (SELECT count(*) FROM maintenance_requests) AS requests"
    )
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="видалити ВСІ дані перед заповненням")
    parser.add_argument("--yes", action="store_true", help="не питати підтвердження для --reset")
    args = parser.parse_args()

    db.init_pool()
    migrate.run(verbose=False)
    with db.transaction():
        has_data = db.fetch_val("SELECT EXISTS (SELECT 1 FROM properties)")
        if has_data and not args.reset:
            print("У базі вже є дані. Щоб перезаписати їх демо-даними, запустіть з --reset.")
            return 1
        if args.reset and has_data and not args.yes:
            answer = input(f"Видалити ВСІ дані в базі «{db.connection_settings()['dbname']}»? [так/ні] ")
            if answer.strip().lower() not in ("так", "y", "yes"):
                print("Скасовано.")
                return 1
        if args.reset:
            reset()
        stats = seed()
    print(f"Готово: {stats['users']} користувачів, {stats['residents']} мешканців, "
          f"{stats['requests']} звернень. Пароль демо-акаунтів: {DEMO_PASSWORD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# REST API DormHub

API запускається з `backend.api:app`; інтерактивна документація доступна
за адресою `/docs`.

## Маршрути поточного етапу

| Метод | Шлях | Призначення |
| --- | --- | --- |
| `GET` | `/health/live` | Перевірити, що процес API працює |
| `GET` | `/health/ready` | Перевірити доступність PostgreSQL |
| `POST` | `/auth/login` | Увійти за ім'ям і прізвищем активного користувача |
| `GET` | `/auth/me` | Отримати поточного користувача та ознаку адміністратора |
| `POST` | `/auth/logout` | Відкликати поточну сесію |
| `GET` | `/users/me` | Отримати профіль поточного користувача |
| `PATCH` | `/me/profile` | Оновити ім'я, прізвище та email користувача |
| `GET` | `/residents/me` і `/residents` | Отримати профіль мешканця або посторінковий список мешканців для адміністратора |
| `GET` | `/rooms`, `/residencies` | Переглянути кімнати й записи про поселення з пагінацією `limit`/`offset` |
| `POST` / `PATCH` | `/rooms` і `/rooms/{room_id}` | Створити або оновити кімнату та її місця |
| `POST` | `/residencies` і `/residencies/{student_id}/checkout` | Поселити або виселити мешканця |
| `GET` | `/parking`, `/requests` | Переглянути паркомісця й ремонтні звернення з пагінацією `limit`/`offset` |
| `POST` | `/requests` | Створити звернення від імені заселеного мешканця |
| `DELETE` | `/requests/{request_id}` | Видалити звернення (адміністратор) |
| `GET` | `/vacancies` | Переглянути вакансії та статуси заявок поточного мешканця |
| `POST` | `/vacancies/{vacancy_id}/applications` | Подати заявку на вакансію від імені мешканця |
| `POST` | `/admin/vacancies` | Створити вакансію від імені адміністратора |
| `PATCH` | `/admin/vacancies/{vacancy_id}` | Частково оновити вакансію (адміністратор) |
| `DELETE` | `/admin/vacancies/{vacancy_id}` | Видалити вакансію та пов’язані заявки (адміністратор) |
| `GET` | `/admin/dorm`, `/rooms/occupancy-report`, `/requests/repeated-report`, `/vacancy-analytics` | Адміністративні звіти |

Усі запити, крім входу та перевірок стану сервісу, потребують заголовка
`Authorization: Bearer <access_token>`. Backend зберігає лише хеш випадкового
токена. Типовий термін дії сесії - 8 годин; його можна змінити за допомогою
параметра `API_SESSION_TTL_HOURS`.

Приклад запиту для оновлення профілю:

```http
PATCH /me/profile
Authorization: Bearer <access_token>
Content-Type: application/json

{"first_name": "Ім’я", "last_name": "Прізвище", "email": "user@example.com"}
```

Створення кімнати:

```http
POST /rooms
Authorization: Bearer <access_token>
Content-Type: application/json

{"room_number": "201", "floor": 2, "capacity": 4, "is_available": true}
```

Успішна відповідь: `201 {"room_id": 12}`.

Перегляд кімнат підтримує пагінацію зі стандартним `limit=50` (максимум 100)
та `offset=0`:

```http
GET /rooms?limit=20&offset=40
Authorization: Bearer <access_token>
```

Відповідь залишається списком кімнат; пагінація застосовується до кімнат до
приєднання місць, тому їхні місця не розділяються між сторінками.

Перегляд паркомісць також підтримує `limit` (типово 50, максимум 100) та
`offset` (типово 0):

```http
GET /parking?limit=20&offset=40
Authorization: Bearer <access_token>
```

Відповідь залишається списком паркомісць.

Для `GET /residencies` і `GET /requests` типовий розмір сторінки — 50 записів
(`limit` від 1 до 100), а `offset` — 0 або більше. Наприклад, друга сторінка
з 20 записів запитується з `limit=20&offset=20`.

```http
GET /residencies?history=true&limit=20&offset=20
Authorization: Bearer <access_token>
```

```http
GET /requests?limit=20&offset=20
Authorization: Bearer <access_token>
```

Обидва маршрути повертають список. У кожному рядку `total_count` показує
загальну кількість доступних записів після фільтрації, до поділу на сторінки.
Історія звернень додається лише до звернень на запитаній сторінці.

Поселення мешканця:

```http
POST /residencies
Authorization: Bearer <access_token>
Content-Type: application/json

{"student_id": 8, "place_id": 21, "reason": "Початкове поселення"}
```

Успішна відповідь: `201 {"residency_id": 34}`.

Створення ремонтного звернення:

```http
POST /requests
Authorization: Bearer <access_token>
Content-Type: application/json

{"category": "Сантехніка", "description": "Протікає кран у кімнаті"}
```

Успішна відповідь: `201 {"request_id": 42}`. Звернення створюється для кімнати
та гуртожитку, де зараз проживає автор, і отримує початковий статус із
`request_statuses`. Створювати звернення можуть лише мешканці, заселені в
кімнату. Початковий статус та категорії потрібно ініціалізувати командою
`python seed_reference_data.py`.

Адміністратор може видалити звернення:

```http
DELETE /requests/42
Authorization: Bearer <access_token>
```

Успішна відповідь: `204 No Content`.

Створення вакансії:

```http
POST /admin/vacancies
Authorization: Bearer <access_token>
Content-Type: application/json

{"company_name": "Example", "job_name": "Assistant"}
```

Успішна відповідь: `201 {"vacancy_id": 12}`. Мешканець подає заявку запитом
`POST /vacancies/12/applications`; успішна відповідь -
`201 {"application_id": 34}`. Мешканець не може подати повторну заявку на ту
саму вакансію: обмеження унікальності PostgreSQL поверне `409 Conflict`.

Адміністратор може змінити лише назву компанії, лише назву посади або обидва
поля через `PATCH /admin/vacancies/{vacancy_id}`. Успішна відповідь —
`204 No Content`:

```http
PATCH /admin/vacancies/12
Authorization: Bearer <access_token>
Content-Type: application/json

{"job_name": "Старший помічник"}
```

Для видалення вакансії адміністратор надсилає
`DELETE /admin/vacancies/{vacancy_id}`. Успішна відповідь —
`204 No Content`. Видалення вакансії каскадно видаляє всі її заявки згідно
з зовнішнім ключем PostgreSQL, тому ця дія незворотна для цих записів.

## Доступ до бази даних

Моделі Peewee з `backend/models.py` відповідають схемі PostgreSQL. Для
стандартних операцій CRUD використовуються запити Peewee; міграції та складні
аналітичні запити з CTE й віконними функціями залишаються параметризованим SQL.

`psycopg2-binary` використовується як драйвер PostgreSQL для Peewee. Код
застосунку більше не створює напряму підключень або курсорів psycopg2.

Під час застосування міграцій `005_remove_announcements.sql` видаляє таблицю
оголошень разом з усіма її даними.

ERD, описи таблиць, обмежень та індексів, а також поведінку транзакцій і
видалення наведено в [schema.md](./schema.md). SQL і приклади адміністративної
аналітики описано в [queries.md](./queries.md).

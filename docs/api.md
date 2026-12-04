# DormHub REST API

The API is served by `backend.api:app`; interactive documentation is available
at `/docs`.

## Endpoints in this phase

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health/live` | Check that the API process is running |
| `GET` | `/health/ready` | Check that PostgreSQL is reachable |
| `POST` | `/auth/login` | Sign in with an active user's first and last name |
| `GET` | `/auth/me` | Read the current user and administrator flag |
| `POST` | `/auth/logout` | Revoke the current session |
| `GET` | `/users/me` | Read the current user's profile |
| `PATCH` | `/me/profile` | Update the current user's name and email |
| `GET` | `/residents/me` and `/residents` | Read the resident profile or the administrator's paginated resident list |
| `GET` | `/rooms`, `/residencies` | Read rooms and residency records |
| `POST` / `PATCH` | `/rooms` and `/rooms/{room_id}` | Create or update a room and its places |
| `POST` | `/residencies` and `/residencies/{student_id}/checkout` | Assign or check out a resident |
| `GET` | `/parking`, `/requests` | Read parking and maintenance data |
| `GET` | `/vacancies` | List vacancies and the current resident's application statuses |
| `POST` | `/vacancies/{vacancy_id}/applications` | Submit an application as a resident |
| `POST` | `/admin/vacancies` | Create a vacancy as an administrator |
| `GET` | `/admin/dorm`, `/rooms/occupancy-report`, `/requests/repeated-report`, `/vacancy-analytics` | Administrator reports |

Except for login and health checks, requests require
`Authorization: Bearer <access_token>`. The backend stores only a hash of the
random token. Sessions expire after 8 hours by default; configure
`API_SESSION_TTL_HOURS` to change this value.

Login is passwordless for the MVP and does not prove a person's identity. Do
not expose the API to untrusted networks.

Profile request example:

```http
PATCH /me/profile
Authorization: Bearer <access_token>
Content-Type: application/json

{"first_name": "Ім’я", "last_name": "Прізвище", "email": "user@example.com"}
```

Room creation:

```http
POST /rooms
Authorization: Bearer <access_token>
Content-Type: application/json

{"room_number": "201", "floor": 2, "capacity": 4, "is_available": true}
```

Successful response: `201 {"room_id": 12}`.

Residency assignment:

```http
POST /residencies
Authorization: Bearer <access_token>
Content-Type: application/json

{"student_id": 8, "place_id": 21, "reason": "Initial assignment"}
```

Successful response: `201 {"residency_id": 34}`.

Vacancy creation:

```http
POST /admin/vacancies
Authorization: Bearer <access_token>
Content-Type: application/json

{"company_name": "Example", "job_name": "Assistant"}
```

Successful response: `201 {"vacancy_id": 12}`. Residents apply with
`POST /vacancies/12/applications`; a successful response is
`201 {"application_id": 34}`. A resident cannot apply for the same vacancy
twice; PostgreSQL's unique constraint returns `409 Conflict`.

## Database access

Peewee models in `backend/models.py` map the existing PostgreSQL schema. Standard
CRUD operations use Peewee queries; migration files and analytical CTE/window
queries remain parameterized SQL.

`psycopg2-binary` remains installed as Peewee's PostgreSQL driver. Application
code no longer creates psycopg2 connections or cursors directly.

Migration `005_remove_announcements.sql` drops the announcements table and all
of its data when migrations are applied.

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

Validation errors return 422, unauthenticated requests 401, forbidden
operations 403, unique conflicts 409, and backend/database failures 503.

# API «Гуртом»

Усі маршрути мають префікс `/api`. Інтерактивна документація (OpenAPI):
`/api/docs`. Формат - JSON; час - ISO 8601 з часовим поясом (сервер працює в
`Europe/Kyiv`).

## Автентифікація

`Authorization: Bearer <token>`. Токен видають `register`, `login`,
`demo-login`; у базі зберігається лише SHA-256 від токена. Термін дії -
`API_SESSION_TTL_HOURS` (типово 7 діб).

Коди помилок: `401` - немає або недійсна сесія, `403` - немає прав, `404` -
не знайдено (також для чужих об'єктів), `409` - конфлікт стану (подвійне
бронювання, місце вже зайняте, повторна дія), `422` - неправильні дані,
`429` - забагато спроб входу. Тіло помилки: `{"detail": "текст українською"}`.

| Метод і шлях | Призначення |
| --- | --- |
| `POST /auth/register` | реєстрація (email, пароль, ім'я, прізвище, телефон) |
| `POST /auth/login` | вхід; обмеження 8 спроб за 15 хв |
| `POST /auth/demo-login` | вхід у демо-акаунт за роллю (лише `DEMO_MODE=true`) |
| `GET /auth/config` | назва застосунку, чи ввімкнено демо |
| `POST /auth/logout`, `/auth/logout-all` | вихід з поточного / усіх пристроїв |
| `POST /auth/forgot-password`, `/auth/reset-password` | відновлення пароля (посилання діє 1 год) |
| `GET/PATCH /me`, `POST /me/password` | профіль, зміна пароля (інші сесії закриваються) |
| `GET /me/notifications`, `POST /me/notifications/read` | сповіщення |

## Файли

| `POST /media` | завантаження (jpg/png/webp/pdf, до `MAX_UPLOAD_MB`), тип перевіряється за вмістом |
| --- | --- |
| `GET /media/{key}` | файл; документи заявок бачать лише автор і персонал резиденції |

## Каталог і поселення

| Метод і шлях | Призначення |
| --- | --- |
| `GET /catalog/cities`, `/catalog/properties`, `/catalog/properties/{id}` | публічний каталог (фільтри `city`, `q`, `kind`, `max_price`, `university`) |
| `GET /benefits` | пільги та бали |
| `POST /applications`, `GET /applications/my` | заявка з пільгами й документами |
| `POST /applications/{id}/cancel`, `/accept`, `/decline` | дії студента; `accept` створює договір |
| `GET /contracts/{id}`, `POST /contracts/{id}/sign` | договір, підпис (повне ім'я + згода) |
| `GET /join/{code}`, `POST /claims`, `GET /claims/my`, `POST /claims/{id}/cancel` | «я тут живу» за кодом гуртожитку |
| `GET /tenancy`, `POST /tenancy/condition-report` | моя кімната, сусіди, акт стану |

Персонал (`/staff/{property_id}/...`): `applications` (черга з `priority_score`
і `queue_position`), `applications/{id}/verify|free-places|offer|reject|check-in`,
`residents` (пошук, сторінки), `residents/{student_id}/check-out|move`,
`free-places`, `claims`, `claims/{id}/decide`, `condition-reports`,
`rooms`, `places/{id}`, `room-types`, `periods`, `settings`, `photos`,
`join-code`.

## Життя в гуртожитку

| Група | Мешканець | Персонал (`/staff/{property_id}/...`) |
| --- | --- | --- |
| Головна | `GET /home` | `GET dashboard` |
| Оголошення | `GET /announcements`, `POST /announcements/{id}/read`, `/ack` | `POST announcements`, `DELETE announcements/{id}`, `GET .../pending`, `POST .../remind` |
| Чати | `GET /chat/channels`, `GET/POST /chat/channels/{id}/messages`, `POST .../read`, `DELETE /chat/messages/{id}`, `POST /chat/messages/{id}/report` | `GET reports`, `POST reports/{id}/resolve` |
| Ремонт | `GET /maintenance/categories`, `GET/POST /maintenance`, `POST /maintenance/{id}/cancel`, `/rate` | `GET maintenance`, `GET technicians`, `POST maintenance/{id}/update` |
| Посилки | `GET /parcels` | `GET/POST parcels`, `POST parcels/{id}/handover` (код), `/return` |
| Бронювання | `GET /facilities`, `GET /facilities/{id}/slots?day=`, `POST /facilities/{id}/bookings`, `GET /facilities/bookings/my`, `DELETE /facilities/bookings/{id}` | `GET/POST facilities`, `PUT facilities/{id}` |
| Гості | `GET/POST /guests`, `POST /guests/{id}/cancel` | `GET guests?day=&pending=`, `POST guests/{id}` (`approve`, `reject`, `check_in`, `check_out`) |
| Події | `GET /events`, `POST/DELETE /events/{id}/rsvp` | `POST events`, `POST events/{id}/cancel` |
| Барахолка | `GET/POST /market`, `POST /market/{id}/close` | - |
| Безпека | `GET /safety` | `PUT building-status`, `POST/PUT/DELETE shelters`, `POST/DELETE contacts` |

### WebSocket чату

`GET /api/chat/ws?token=<token>[&property_id=]`. Сервер надсилає
`{"type":"message","message":{...}}` і `{"type":"deleted","message_id":N}`
для каналів, доступних користувачу. Клієнт може надсилати `ping`, відповідь -
`{"type":"pong"}`. Пропущене після перепідключення довантажується через REST.

## Адміністрування

| `GET/POST /admin/organizations` | організації (створює суперадмін) |
| --- | --- |
| `GET/POST /admin/properties` | резиденції |
| `GET/POST /admin/properties/{id}/staff`, `DELETE .../staff/{assignment_id}` | команда; комендант може додавати й прибирати техніків |
| `GET /admin/properties/{id}/audit` | журнал дій |

## Службові

`GET /health/live`, `GET /health/ready` (перевіряє базу).

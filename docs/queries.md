# Аналітичні запити DormHub

Наведені SQL-фрагменти відповідають запитам у `backend/repository.py`.
Backend виконує їх параметризовано; клієнт отримує готовий JSON, а не SQL.
Приклади результатів нижче.

## Вільні місця по кімнатах

**Бізнес-питання:** скільки мешканців і вільних місць у кожній кімнаті
адміністратора?

Джерело: `get_room_occupancy_report`; `%s` параметризовано значенням
`dorm_id`, отриманим із `dorm_admins` для поточного користувача.

```sql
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
```

`LEFT JOIN` зберігає кімнати без мешканців; `COUNT(DISTINCT ...)` не рахує
одного мешканця повторно. Різниця місткості й кількості мешканців - `free_places`.
`HAVING` приховує кімнати, де поточний лічильник перевищує місткість, замість
того щоб показувати від'ємне число вільних місць. Сортування стабільне для
кімнат одного поверху.

Приклад відповіді:

| dorm_number | room_id | room_number | floor | capacity | resident_count | free_places |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 4 | 12 | 201 | 2 | 4 | 3 | 1 |
| 4 | 13 | 202 | 2 | 2 | 0 | 2 |

## Повторювані ремонтні звернення

**Бізнес-питання:** у яких категоріях і на яких поверхах накопичилось
щонайменше два звернення, і як ці групи ранжуються всередині категорії?

Джерело: `get_repeated_request_report`; `%s` - `dorm_id` адміністратора.

```sql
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
```

Перший CTE агрегує кількість звернень і кількість унікальних авторів за
категорією та поверхом, відкидаючи групи з одним зверненням. `RANK()` ранжує
поверхи в межах категорії: більше звернень має пріоритет, а при однаковій
кількості - більше різних авторів. Фінальне сортування задає порядок видачі.
`floor` може бути `NULL`, якщо поверх не заданий у кімнаті.

Приклад відповіді:

| category | floor | request_count | resident_count | category_rank |
| --- | ---: | ---: | ---: | ---: |
| сантехніка | 3 | 5 | 4 | 1 |
| сантехніка | 2 | 3 | 3 | 2 |
| електрика | 1 | 2 | 2 | 1 |

## Популярність вакансій і статуси заявок

**Бізнес-питання:** скільки заявок отримала кожна вакансія та скільки заявок
перебуває у кожному з бізнес-статусів?

Джерело: `get_vacancy_application_report`. Запит не приймає параметр
гуртожитку: вакансії та заявки в поточній схемі глобальні, тому результат
охоплює всю систему.

```sql
SELECT v.vacancy_id, v.company_name, v.job_name,
       COUNT(a.application_id)::int AS total_applications,
       COUNT(DISTINCT a.student_id)::int AS applicant_count,
       COUNT(*) FILTER (WHERE a.status = 'submitted')::int AS submitted_count,
       COUNT(*) FILTER (WHERE a.status = 'accepted')::int AS accepted_count,
       COUNT(*) FILTER (WHERE a.status = 'rejected')::int AS rejected_count
FROM vacancies AS v
LEFT JOIN applications AS a ON a.vacancy_id = v.vacancy_id
GROUP BY v.vacancy_id, v.company_name, v.job_name
ORDER BY total_applications DESC, v.company_name, v.job_name
```

`LEFT JOIN` включає вакансії без заявок, для яких лічильники дорівнюють нулю.
`total_applications` рахує записи заявок, `applicant_count` - унікальних
студентів, а `FILTER` рахує кожен статус окремо.

Приклад відповіді:

| vacancy_id | company_name | job_name | total_applications | applicant_count | submitted_count | accepted_count | rejected_count |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 12 | Example | Помічник | 3 | 3 | 1 | 1 | 1 |
| 13 | Demo LLC | Стажер | 0 | 0 | 0 | 0 | 0 |

## Виклик API

Звіти повертаються захищеними маршрутами:

- `GET /rooms/occupancy-report`
- `GET /requests/repeated-report`
- `GET /vacancy-analytics`

Перші два звіти доступні адміністратору свого гуртожитку; `vacancy-analytics` також вимагає адміністратора, але агрегація глобальна. Точні маршрути й формат помилок описані в [api.md](./api.md).

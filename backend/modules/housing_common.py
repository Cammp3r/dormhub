"""Спільна логіка житла: вільні місця, протермінування пропозицій, бали черги."""
from backend import database as db
from backend.common import notify

BENEFIT_POINTS = {
    "orphan": 50,
    "idp": 40,
    "disability": 40,
    "veteran_family": 35,
    "large_family": 20,
    "low_income": 15,
}

BENEFIT_LABELS = {
    "orphan": "Дитина-сирота / позбавлена батьківського піклування",
    "idp": "Внутрішньо переміщена особа (ВПО)",
    "disability": "Особа з інвалідністю",
    "veteran_family": "Сім'я захисника / загиблого захисника",
    "large_family": "Багатодітна сім'я",
    "low_income": "Малозабезпечена сім'я",
}

# Місце вільне, якщо кімната й місце відкриті, на ньому ніхто не живе
# і воно не утримується активною пропозицією чи договором.
FREE_PLACES_SQL = """
    SELECT rp.place_id, rp.place_number, r.room_id, r.room_number, r.floor,
           r.room_type_id, r.property_id
    FROM room_places rp
    JOIN rooms r ON r.room_id = rp.room_id
    WHERE r.is_available AND rp.is_available AND rp.place_number <= r.capacity
      AND NOT EXISTS (SELECT 1 FROM students s WHERE s.place_id = rp.place_id)
      AND NOT EXISTS (
          SELECT 1 FROM housing_applications a
          WHERE a.offered_place_id = rp.place_id
            AND a.status IN ('offered', 'accepted', 'signed')
      )
"""

# Бали пріоритету: пільги (підтверджені повністю, непідтверджені наполовину)
# + віддаленість дому (до 30 балів) + курс (першокурсникам більше).
PRIORITY_SQL = """
    (
      COALESCE((
        SELECT sum(CASE b
            WHEN 'orphan' THEN 50 WHEN 'idp' THEN 40 WHEN 'disability' THEN 40
            WHEN 'veteran_family' THEN 35 WHEN 'large_family' THEN 20
            WHEN 'low_income' THEN 15 ELSE 0 END)
        FROM unnest(a.benefits) AS b
      ), 0) * CASE WHEN a.benefits_verified THEN 1.0 ELSE 0.5 END
      + LEAST(a.distance_km / 20.0, 30)
      + CASE WHEN u.study_year = 1 THEN 10 ELSE 0 END
    )::numeric(6, 1)
"""


def expire_offers() -> int:
    """Пропозиції, на які не відповіли вчасно, повертають місце в пул."""
    with db.transaction():
        expired = db.fetch_all(
            """
            UPDATE housing_applications
            SET status = 'expired', updated_at = now()
            WHERE status = 'offered' AND offer_expires_at < now()
            RETURNING application_id, user_id
            """
        )
        for row in expired:
            notify(
                row["user_id"],
                "application",
                "Термін пропозиції минув",
                "Ви не відповіли на пропозицію місця вчасно. Можна подати нову заявку.",
                "/applications",
            )
        return len(expired)

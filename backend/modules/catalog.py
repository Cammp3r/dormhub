"""Публічний каталог резиденцій: пошук, сторінка резиденції, типи кімнат."""
from fastapi import APIRouter

from backend import database as db
from backend.common import media_url
from backend.deps import not_found
from backend.modules.housing_common import FREE_PLACES_SQL, expire_offers
from backend.modules.media import media_for

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


@router.get("/cities")
def cities():
    return db.fetch_all(
        """
        SELECT city, count(*)::int AS properties
        FROM properties WHERE is_published
        GROUP BY city ORDER BY count(*) DESC, city
        """
    )


@router.get("/properties")
def list_properties(
    city: str | None = None,
    q: str | None = None,
    kind: str | None = None,
    max_price: float | None = None,
    university: str | None = None,
):
    expire_offers()
    rows = db.fetch_all(
        f"""
        WITH free AS ({FREE_PLACES_SQL})
        SELECT * FROM (
        SELECT p.property_id, p.name, p.city, p.address, p.description, p.amenities,
               p.nearby_universities, o.name AS organization_name, o.kind AS organization_kind,
               m.storage_key AS cover_key,
               min(t.price_month) AS price_from,
               max(t.price_month) AS price_to,
               array_remove(array_agg(DISTINCT t.kind), NULL) AS room_kinds,
               (SELECT count(*) FROM free f WHERE f.property_id = p.property_id)::int AS free_places
        FROM properties p
        JOIN organizations o ON o.organization_id = p.organization_id
        LEFT JOIN media m ON m.media_id = p.cover_media_id
        LEFT JOIN room_types t ON t.property_id = p.property_id AND t.is_active
        WHERE p.is_published
          AND (%(city)s::text IS NULL OR p.city = %(city)s)
          AND (%(q)s::text IS NULL OR p.name ILIKE %(like)s OR p.address ILIKE %(like)s
               OR o.name ILIKE %(like)s)
          AND (%(university)s::text IS NULL OR EXISTS (
               SELECT 1 FROM unnest(p.nearby_universities) u WHERE u ILIKE %(uni_like)s))
        GROUP BY p.property_id, o.name, o.kind, m.storage_key
        HAVING (%(kind)s::text IS NULL OR %(kind)s = ANY(array_agg(t.kind)))
           AND (%(max_price)s::numeric IS NULL OR min(t.price_month) <= %(max_price)s)
        ) listing
        ORDER BY free_places > 0 DESC, name
        """,
        {
            "city": city or None,
            "q": q or None,
            "like": f"%{q}%" if q else None,
            "kind": kind or None,
            "max_price": max_price,
            "university": university or None,
            "uni_like": f"%{university}%" if university else None,
        },
    )
    for row in rows:
        row["cover_url"] = media_url(row.pop("cover_key"))
    return rows


@router.get("/properties/{property_id}")
def property_detail(property_id: int):
    expire_offers()
    prop = db.fetch_one(
        """
        SELECT p.property_id, p.name, p.city, p.address, p.description, p.amenities,
               p.nearby_universities, p.rules, p.check_in_info, p.floors, p.lat, p.lng,
               p.contact_phone, p.contact_email, p.guest_hours_from, p.guest_hours_to,
               p.organization_id, o.name AS organization_name, o.kind AS organization_kind,
               m.storage_key AS cover_key
        FROM properties p
        JOIN organizations o ON o.organization_id = p.organization_id
        LEFT JOIN media m ON m.media_id = p.cover_media_id
        WHERE p.property_id = %s AND p.is_published
        """,
        (property_id,),
    )
    if prop is None:
        raise not_found("Резиденцію не знайдено")
    prop["cover_url"] = media_url(prop.pop("cover_key"))
    prop["photos"] = media_for("property", [property_id]).get(property_id, [])
    room_types = db.fetch_all(
        f"""
        WITH free AS ({FREE_PLACES_SQL})
        SELECT t.room_type_id, t.name, t.kind, t.beds_per_room, t.area_m2, t.price_month,
               t.description, t.amenities,
               (SELECT count(*) FROM free f WHERE f.room_type_id = t.room_type_id)::int AS free_places
        FROM room_types t
        WHERE t.property_id = %s AND t.is_active
        ORDER BY t.sort_order, t.price_month
        """,
        (property_id,),
    )
    photos = media_for("room_type", [t["room_type_id"] for t in room_types])
    for room_type in room_types:
        room_type["photos"] = photos.get(room_type["room_type_id"], [])
    prop["room_types"] = room_types
    prop["shelters"] = db.fetch_all(
        """
        SELECT shelter_id, name, address, description, capacity, walk_minutes,
               has_power, has_water, has_internet, is_accessible, lat, lng
        FROM shelters WHERE property_id = %s ORDER BY walk_minutes NULLS LAST, name
        """,
        (property_id,),
    )
    prop["periods"] = db.fetch_all(
        """
        SELECT period_id, name, starts_on, ends_on FROM academic_periods
        WHERE organization_id = %s AND applications_open AND ends_on > CURRENT_DATE
        ORDER BY starts_on
        """,
        (prop["organization_id"],),
    )
    return prop

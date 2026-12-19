"""Головна мешканця та дашборд персоналу резиденції."""
from fastapi import APIRouter

from backend import database as db
from backend.deps import CurrentUserDep, require_work
from backend.modules.housing_common import expire_offers
from backend.modules.safety import alert_status, building_status

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/home")
def home(user: CurrentUserDep):
    """Усе, що мешканцю треба побачити одразу після входу."""
    res = user.residency
    if res is None:
        expire_offers()
        return {
            "resident": False,
            "applications": db.fetch_all(
                """
                SELECT a.application_id, a.status, a.offer_expires_at, p.name AS property_name,
                       ap.name AS period_name
                FROM housing_applications a
                JOIN properties p ON p.property_id = a.property_id
                JOIN academic_periods ap ON ap.period_id = a.period_id
                WHERE a.user_id = %s AND a.status IN ('submitted', 'offered', 'accepted', 'signed')
                ORDER BY a.created_at DESC
                """,
                (user.user_id,),
            ),
            "claim": db.fetch_one(
                "SELECT claim_id, status, room_number FROM residency_claims "
                "WHERE user_id = %s AND status = 'pending'",
                (user.user_id,),
            ),
        }
    pid = res.property_id
    return {
        "resident": True,
        "building": building_status(pid),
        "alert": alert_status(pid),
        "nearest_shelter": db.fetch_one(
            "SELECT shelter_id, name, address, walk_minutes FROM shelters WHERE property_id = %s "
            "ORDER BY walk_minutes NULLS LAST LIMIT 1",
            (pid,),
        ),
        "announcements": db.fetch_all(
            """
            SELECT a.announcement_id, a.title, a.priority, a.requires_ack, a.created_at,
                   ar.read_at, ar.acknowledged_at
            FROM announcements a
            LEFT JOIN announcement_reads ar ON ar.announcement_id = a.announcement_id
                 AND ar.user_id = %s
            WHERE a.property_id = %s AND a.deleted_at IS NULL
              AND (a.floor IS NULL OR a.floor = %s)
              AND (ar.read_at IS NULL OR (a.requires_ack AND ar.acknowledged_at IS NULL))
            ORDER BY a.priority = 'urgent' DESC, a.requires_ack DESC, a.created_at DESC
            LIMIT 3
            """,
            (user.user_id, pid, res.floor),
        ),
        "parcels": db.fetch_all(
            "SELECT parcel_id, carrier, pickup_code, received_at FROM parcels "
            "WHERE recipient_id = %s AND status = 'awaiting' ORDER BY received_at",
            (user.user_id,),
        ),
        "bookings": db.fetch_all(
            """
            SELECT b.booking_id, b.starts_at, b.ends_at, f.name, f.kind
            FROM facility_bookings b JOIN facilities f ON f.facility_id = b.facility_id
            WHERE b.user_id = %s AND b.status = 'active' AND b.ends_at > now()
            ORDER BY b.starts_at LIMIT 3
            """,
            (user.user_id,),
        ),
        "requests": db.fetch_all(
            """
            SELECT request_id, category, state, updated_at FROM maintenance_requests
            WHERE author_id = %s AND state IN ('new', 'assigned', 'in_progress', 'resolved')
            ORDER BY updated_at DESC LIMIT 3
            """,
            (user.user_id,),
        ),
        "events": db.fetch_all(
            """
            SELECT e.event_id, e.title, e.starts_at, e.location,
                   EXISTS (SELECT 1 FROM event_rsvps r WHERE r.event_id = e.event_id
                           AND r.user_id = %s) AS is_going
            FROM events e
            WHERE e.property_id = %s AND e.cancelled_at IS NULL AND e.starts_at > now()
            ORDER BY e.starts_at LIMIT 3
            """,
            (user.user_id, pid),
        ),
        "guests_today": db.fetch_val(
            "SELECT count(*) FROM guest_visits WHERE host_id = %s AND status IN ('approved', 'checked_in') "
            "AND starts_at::date = CURRENT_DATE",
            (user.user_id,),
        ),
        "condition_report_due": db.fetch_val(
            """
            SELECT h.started_at > now() - interval '14 days' AND NOT EXISTS (
                SELECT 1 FROM condition_reports cr WHERE cr.residency_id = h.residency_id)
            FROM residencies h WHERE h.residency_id = %s
            """,
            (res.residency_id,),
        ) if res.residency_id else False,
    }


@router.get("/staff/{property_id}/dashboard")
def staff_dashboard(property_id: int, user: CurrentUserDep):
    require_work(user, property_id)
    expire_offers()
    occupancy = db.fetch_one(
        """
        SELECT count(*)::int AS beds,
               count(s.student_id)::int AS occupied,
               count(*) FILTER (WHERE s.student_id IS NULL AND EXISTS (
                   SELECT 1 FROM housing_applications a WHERE a.offered_place_id = rp.place_id
                   AND a.status IN ('offered', 'accepted', 'signed')))::int AS reserved
        FROM room_places rp
        JOIN rooms r ON r.room_id = rp.room_id
        LEFT JOIN students s ON s.place_id = rp.place_id
        WHERE r.property_id = %s AND rp.place_number <= r.capacity
          AND r.is_available AND rp.is_available
        """,
        (property_id,),
    )
    by_floor = db.fetch_all(
        """
        SELECT r.floor, count(*)::int AS beds, count(s.student_id)::int AS occupied
        FROM room_places rp
        JOIN rooms r ON r.room_id = rp.room_id
        LEFT JOIN students s ON s.place_id = rp.place_id
        WHERE r.property_id = %s AND rp.place_number <= r.capacity
        GROUP BY r.floor ORDER BY r.floor NULLS LAST
        """,
        (property_id,),
    )
    applications = {
        row["status"]: row["count"]
        for row in db.fetch_all(
            "SELECT status, count(*)::int AS count FROM housing_applications "
            "WHERE property_id = %s GROUP BY status",
            (property_id,),
        )
    }
    maintenance = {
        row["state"]: row["count"]
        for row in db.fetch_all(
            "SELECT state, count(*)::int AS count FROM maintenance_requests "
            "WHERE property_id = %s GROUP BY state",
            (property_id,),
        )
    }
    # Середній час виконання та оцінка за останні 30 днів.
    quality = db.fetch_one(
        """
        SELECT round(avg(extract(epoch FROM resolved_at - created_at) / 3600)::numeric, 1)
                   AS avg_resolution_hours,
               round(avg(rating)::numeric, 2) AS avg_rating,
               count(*)::int AS resolved_30d
        FROM maintenance_requests
        WHERE property_id = %s AND resolved_at > now() - interval '30 days'
        """,
        (property_id,),
    )
    by_category = db.fetch_all(
        """
        SELECT category, count(*)::int AS count
        FROM maintenance_requests
        WHERE property_id = %s AND created_at > now() - interval '90 days'
        GROUP BY category ORDER BY count(*) DESC LIMIT 8
        """,
        (property_id,),
    )
    # Охоплення оголошень з обов'язковим ознайомленням за 30 днів.
    reach = db.fetch_one(
        """
        WITH recent AS (
            SELECT a.announcement_id, a.floor FROM announcements a
            WHERE a.property_id = %(pid)s AND a.requires_ack AND a.deleted_at IS NULL
              AND a.created_at > now() - interval '30 days'
        ), audience AS (
            SELECT rc.announcement_id, count(s.student_id) AS people
            FROM recent rc
            JOIN rooms r ON r.property_id = %(pid)s AND (rc.floor IS NULL OR r.floor = rc.floor)
            JOIN students s ON s.room_id = r.room_id AND s.place_id IS NOT NULL
            GROUP BY rc.announcement_id
        )
        SELECT COALESCE(sum(au.people), 0)::int AS expected,
               (SELECT count(*) FROM announcement_reads ar JOIN recent rc
                ON rc.announcement_id = ar.announcement_id
                WHERE ar.acknowledged_at IS NOT NULL)::int AS acknowledged
        FROM audience au
        """,
        {"pid": property_id},
    )
    counters = db.fetch_one(
        """
        SELECT
          (SELECT count(*) FROM parcels WHERE property_id = %(pid)s AND status = 'awaiting')::int
              AS parcels_awaiting,
          (SELECT count(*) FROM guest_visits WHERE property_id = %(pid)s AND status = 'pending')::int
              AS guests_pending,
          (SELECT count(*) FROM guest_visits WHERE property_id = %(pid)s
              AND status IN ('approved', 'checked_in') AND starts_at::date = CURRENT_DATE)::int
              AS guests_today,
          (SELECT count(*) FROM residency_claims WHERE property_id = %(pid)s AND status = 'pending')::int
              AS claims_pending,
          (SELECT count(*) FROM message_reports rep JOIN messages m ON m.message_id = rep.message_id
              JOIN channels c ON c.channel_id = m.channel_id
              WHERE c.property_id = %(pid)s AND rep.status = 'open')::int AS reports_open,
          (SELECT count(*) FROM condition_reports cr JOIN residencies h ON h.residency_id = cr.residency_id
              JOIN rooms r ON r.room_id = h.room_id
              WHERE r.property_id = %(pid)s AND cr.reviewed_at IS NULL)::int AS reports_to_review,
          (SELECT count(*) FROM facility_bookings b JOIN facilities f ON f.facility_id = b.facility_id
              WHERE f.property_id = %(pid)s AND b.status = 'active'
              AND b.starts_at::date = CURRENT_DATE)::int AS bookings_today
        """,
        {"pid": property_id},
    )
    return {
        "occupancy": occupancy,
        "by_floor": by_floor,
        "applications": applications,
        "maintenance": maintenance,
        "maintenance_quality": quality,
        "maintenance_by_category": by_category,
        "announcement_reach": reach,
        "building": building_status(property_id),
        "alert": alert_status(property_id),
        **counters,
    }

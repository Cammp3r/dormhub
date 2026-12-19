"""Спільні дії: сповіщення, журнал аудиту, пошта, часові хелпери."""
import json
import logging
import smtplib
from datetime import datetime
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from backend import database as db
from backend.config import settings

logger = logging.getLogger("gurtom")
KYIV = ZoneInfo(settings.timezone)


def now_kyiv() -> datetime:
    return datetime.now(KYIV)


def notify(user_ids, kind: str, title: str, body: str = "", link: str | None = None) -> None:
    """Створює сповіщення в застосунку для одного або кількох користувачів."""
    if isinstance(user_ids, int):
        user_ids = [user_ids]
    user_ids = sorted(set(user_ids))
    if not user_ids:
        return
    db.execute(
        """
        INSERT INTO notifications (user_id, kind, title, body, link)
        SELECT unnest(%s::int[]), %s, %s, %s, %s
        """,
        (user_ids, kind, title, body, link),
    )


def property_staff_ids(property_id: int) -> list[int]:
    rows = db.fetch_all(
        """
        SELECT DISTINCT ra.user_id FROM role_assignments ra
        JOIN properties p ON p.property_id = %s
        WHERE (ra.role = 'staff' AND ra.property_id = p.property_id)
           OR (ra.role = 'org_admin' AND ra.organization_id = p.organization_id)
        """,
        (property_id,),
    )
    return [row["user_id"] for row in rows]


def property_resident_ids(property_id: int, floor: int | None = None) -> list[int]:
    rows = db.fetch_all(
        """
        SELECT s.user_id FROM students s
        JOIN rooms r ON r.room_id = s.room_id
        WHERE r.property_id = %s AND s.place_id IS NOT NULL
          AND (%s::int IS NULL OR r.floor = %s::int)
        """,
        (property_id, floor, floor),
    )
    return [row["user_id"] for row in rows]


def audit(actor_id: int | None, property_id: int | None, action: str,
          entity_type: str, entity_id: int | None = None, **details) -> None:
    db.execute(
        """
        INSERT INTO audit_log (actor_id, property_id, action, entity_type, entity_id, details)
        VALUES (%s, %s, %s, %s, %s, %s::jsonb)
        """,
        (actor_id, property_id, action, entity_type, entity_id,
         json.dumps(details, ensure_ascii=False, default=str)),
    )


def send_email(to: str, subject: str, text: str) -> None:
    """Надсилає лист через SMTP; без налаштованого SMTP пише лист у журнал."""
    if not settings.smtp_host:
        logger.warning("EMAIL (SMTP не налаштовано) до %s: %s\n%s", to, subject, text)
        return
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_user:
                smtp.starttls()
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except OSError:
        logger.exception("Не вдалося надіслати лист до %s", to)


def media_url(storage_key: str | None) -> str | None:
    return f"/api/media/{storage_key}" if storage_key else None

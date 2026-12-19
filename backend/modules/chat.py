"""Чати резиденції та поверхів з оновленням у реальному часі (WebSocket).

Доступ визначається поточним проживанням: канал резиденції бачать усі її
мешканці, канал поверху - мешканці цього поверху; персонал бачить усі канали
своєї резиденції й модерує їх. Після виселення доступ зникає автоматично.
"""
import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

from backend import database as db
from backend.common import audit, media_url, property_staff_ids, notify
from backend.deps import (
    CurrentUser,
    CurrentUserDep,
    forbidden,
    load_user,
    member_property_id,
    not_found,
    require_manage,
)
from backend.security import token_hash

router = APIRouter(prefix="/api", tags=["chat"])
logger = logging.getLogger("gurtom.chat")


class Hub:
    """Підключені WebSocket-клієнти та канали, на які вони мають доступ."""

    def __init__(self):
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: dict[WebSocket, set[int]] = {}

    async def connect(self, ws: WebSocket, channel_ids: set[int]):
        self.loop = asyncio.get_running_loop()
        self.clients[ws] = channel_ids

    def disconnect(self, ws: WebSocket):
        self.clients.pop(ws, None)

    async def _send(self, channel_id: int, payload: str):
        for ws, channels in list(self.clients.items()):
            if channel_id in channels:
                try:
                    await ws.send_text(payload)
                except Exception:  # клієнт уже відключився
                    self.disconnect(ws)

    def publish(self, channel_id: int, event: dict):
        """Викликається з синхронних обробників (пул потоків)."""
        if self.loop is None or not self.clients:
            return
        payload = json.dumps(jsonable_encoder(event), ensure_ascii=False)
        asyncio.run_coroutine_threadsafe(self._send(channel_id, payload), self.loop)


hub = Hub()


def _ensure_channels(property_id: int, floor: int | None = None) -> None:
    db.execute(
        "INSERT INTO channels (property_id, kind, name) VALUES (%s, 'property', 'Уся резиденція') "
        "ON CONFLICT DO NOTHING",
        (property_id,),
    )
    if floor is not None:
        db.execute(
            "INSERT INTO channels (property_id, kind, floor, name) VALUES (%s, 'floor', %s, %s) "
            "ON CONFLICT DO NOTHING",
            (property_id, floor, f"{floor} поверх"),
        )


def accessible_channel_ids(user: CurrentUser, property_id: int) -> list[int]:
    if user.can_work(property_id):
        floors = [r["floor"] for r in db.fetch_all(
            "SELECT DISTINCT r.floor FROM students s JOIN rooms r ON r.room_id = s.room_id "
            "WHERE r.property_id = %s AND s.place_id IS NOT NULL AND r.floor IS NOT NULL",
            (property_id,))]
        _ensure_channels(property_id)
        for floor in floors:
            _ensure_channels(property_id, floor)
        rows = db.fetch_all("SELECT channel_id FROM channels WHERE property_id = %s", (property_id,))
    else:
        floor = user.residency.floor if user.residency else None
        _ensure_channels(property_id, floor)
        rows = db.fetch_all(
            "SELECT channel_id FROM channels WHERE property_id = %s "
            "AND (kind = 'property' OR floor = %s)",
            (property_id, floor),
        )
    return [row["channel_id"] for row in rows]


def _channel_for(user: CurrentUser, channel_id: int) -> dict:
    channel = db.fetch_one("SELECT * FROM channels WHERE channel_id = %s", (channel_id,))
    if channel is None:
        raise not_found("Канал не знайдено")
    if user.can_work(channel["property_id"]):
        return channel
    res = user.residency
    if res is None or res.property_id != channel["property_id"]:
        raise forbidden("Немає доступу до цього чату")
    if channel["kind"] == "floor" and channel["floor"] != res.floor:
        raise forbidden("Це чат іншого поверху")
    return channel


MESSAGE_SELECT = """
    SELECT m.message_id, m.channel_id, m.body, m.reply_to_id, m.created_at, m.deleted_at,
           m.author_id, u.first_name || ' ' || left(u.last_name, 1) || '.' AS author_name,
           av.storage_key AS avatar_key,
           r.room_number AS author_room,
           EXISTS (SELECT 1 FROM role_assignments ra JOIN channels c ON c.channel_id = m.channel_id
                   WHERE ra.user_id = m.author_id AND
                         ((ra.role IN ('staff', 'technician') AND ra.property_id = c.property_id)
                          OR ra.role IN ('org_admin', 'superadmin'))) AS author_is_staff,
           rm.body AS reply_body, ru.first_name AS reply_author
    FROM messages m
    JOIN users u ON u.user_id = m.author_id
    LEFT JOIN media av ON av.media_id = u.avatar_media_id
    LEFT JOIN students s ON s.user_id = u.user_id
    LEFT JOIN rooms r ON r.room_id = s.room_id
    LEFT JOIN messages rm ON rm.message_id = m.reply_to_id
    LEFT JOIN users ru ON ru.user_id = rm.author_id
"""


def _present(row: dict) -> dict:
    row["avatar_url"] = media_url(row.pop("avatar_key"))
    if row["deleted_at"] is not None:
        row["body"] = ""
    return row


@router.get("/chat/channels")
def channels(user: CurrentUserDep, property_id: int | None = None):
    pid = member_property_id(user, property_id)
    with db.transaction():
        ids = accessible_channel_ids(user, pid)
        return db.fetch_all(
            """
            SELECT c.channel_id, c.kind, c.floor, c.name,
                   lm.body AS last_body, lm.created_at AS last_at, lu.first_name AS last_author,
                   (SELECT count(*) FROM messages m WHERE m.channel_id = c.channel_id
                      AND m.deleted_at IS NULL AND m.author_id <> %s
                      AND m.message_id > COALESCE(cr.last_read_message_id, 0))::int AS unread
            FROM channels c
            LEFT JOIN channel_reads cr ON cr.channel_id = c.channel_id AND cr.user_id = %s
            LEFT JOIN LATERAL (
                SELECT body, created_at, author_id FROM messages
                WHERE channel_id = c.channel_id AND deleted_at IS NULL
                ORDER BY message_id DESC LIMIT 1
            ) lm ON TRUE
            LEFT JOIN users lu ON lu.user_id = lm.author_id
            WHERE c.channel_id = ANY(%s)
            ORDER BY c.kind = 'floor', c.floor
            """,
            (user.user_id, user.user_id, ids),
        )


@router.get("/chat/channels/{channel_id}/messages")
def messages(channel_id: int, user: CurrentUserDep, before_id: int | None = None, limit: int = 50):
    _channel_for(user, channel_id)
    rows = db.fetch_all(
        MESSAGE_SELECT + """
        WHERE m.channel_id = %s AND (%s::bigint IS NULL OR m.message_id < %s::bigint)
        ORDER BY m.message_id DESC LIMIT %s
        """,
        (channel_id, before_id, before_id, max(1, min(limit, 100))),
    )
    return [_present(row) for row in reversed(rows)]


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    reply_to_id: int | None = None


@router.post("/chat/channels/{channel_id}/messages", status_code=201)
def send_message(channel_id: int, payload: MessageIn, user: CurrentUserDep):
    _channel_for(user, channel_id)
    body = payload.body.strip()
    if not body:
        raise ValueError("Порожнє повідомлення")
    with db.transaction():
        if payload.reply_to_id is not None and not db.fetch_val(
            "SELECT 1 FROM messages WHERE message_id = %s AND channel_id = %s",
            (payload.reply_to_id, channel_id),
        ):
            raise ValueError("Повідомлення для відповіді не знайдено")
        message_id = db.fetch_val(
            "INSERT INTO messages (channel_id, author_id, body, reply_to_id) VALUES (%s, %s, %s, %s) "
            "RETURNING message_id",
            (channel_id, user.user_id, body, payload.reply_to_id),
        )
        db.execute(
            """
            INSERT INTO channel_reads (channel_id, user_id, last_read_message_id) VALUES (%s, %s, %s)
            ON CONFLICT (channel_id, user_id) DO UPDATE SET last_read_message_id = EXCLUDED.last_read_message_id
            """,
            (channel_id, user.user_id, message_id),
        )
        message = _present(db.fetch_one(MESSAGE_SELECT + " WHERE m.message_id = %s", (message_id,)))
    hub.publish(channel_id, {"type": "message", "message": message})
    return message


@router.post("/chat/channels/{channel_id}/read", status_code=204)
def mark_channel_read(channel_id: int, user: CurrentUserDep, message_id: int = 0):
    _channel_for(user, channel_id)
    last = message_id or db.fetch_val(
        "SELECT COALESCE(max(message_id), 0) FROM messages WHERE channel_id = %s", (channel_id,)
    )
    db.execute(
        """
        INSERT INTO channel_reads (channel_id, user_id, last_read_message_id) VALUES (%s, %s, %s)
        ON CONFLICT (channel_id, user_id) DO UPDATE
        SET last_read_message_id = GREATEST(channel_reads.last_read_message_id, EXCLUDED.last_read_message_id)
        """,
        (channel_id, user.user_id, last),
    )


@router.delete("/chat/messages/{message_id}", status_code=204)
def delete_message(message_id: int, user: CurrentUserDep):
    with db.transaction():
        row = db.fetch_one(
            "SELECT m.message_id, m.author_id, m.channel_id, c.property_id FROM messages m "
            "JOIN channels c ON c.channel_id = m.channel_id WHERE m.message_id = %s FOR UPDATE OF m",
            (message_id,),
        )
        if row is None:
            raise not_found("Повідомлення не знайдено")
        if row["author_id"] != user.user_id and not user.can_manage(row["property_id"]):
            raise forbidden("Видалити можна лише власне повідомлення")
        db.execute(
            "UPDATE messages SET deleted_at = now(), deleted_by = %s WHERE message_id = %s "
            "AND deleted_at IS NULL",
            (user.user_id, message_id),
        )
        if row["author_id"] != user.user_id:
            audit(user.user_id, row["property_id"], "moderate_delete", "message", message_id)
    hub.publish(row["channel_id"], {"type": "deleted", "message_id": message_id})


class ReportIn(BaseModel):
    reason: str = Field(default="", max_length=500)


@router.post("/chat/messages/{message_id}/report", status_code=204)
def report_message(message_id: int, payload: ReportIn, user: CurrentUserDep):
    row = db.fetch_one("SELECT channel_id FROM messages WHERE message_id = %s", (message_id,))
    if row is None:
        raise not_found("Повідомлення не знайдено")
    channel = _channel_for(user, row["channel_id"])
    inserted = db.execute(
        "INSERT INTO message_reports (message_id, reporter_id, reason) VALUES (%s, %s, %s) "
        "ON CONFLICT DO NOTHING",
        (message_id, user.user_id, payload.reason.strip()),
    )
    if inserted:
        notify(property_staff_ids(channel["property_id"]), "moderation", "Скарга на повідомлення в чаті",
               payload.reason.strip()[:160], "/staff/moderation")


@router.get("/staff/{property_id}/reports")
def reports(property_id: int, user: CurrentUserDep, status: str = "open"):
    require_manage(user, property_id)
    return db.fetch_all(
        """
        SELECT rep.report_id, rep.reason, rep.status, rep.created_at,
               m.message_id, m.body, m.deleted_at, m.created_at AS message_at, c.name AS channel_name,
               au.first_name || ' ' || au.last_name AS author_name,
               ru.first_name || ' ' || ru.last_name AS reporter_name
        FROM message_reports rep
        JOIN messages m ON m.message_id = rep.message_id
        JOIN channels c ON c.channel_id = m.channel_id
        JOIN users au ON au.user_id = m.author_id
        JOIN users ru ON ru.user_id = rep.reporter_id
        WHERE c.property_id = %s AND rep.status = %s
        ORDER BY rep.created_at DESC
        """,
        (property_id, status),
    )


class ResolveIn(BaseModel):
    delete_message: bool


@router.post("/staff/{property_id}/reports/{report_id}/resolve", status_code=204)
def resolve_report(property_id: int, report_id: int, payload: ResolveIn, user: CurrentUserDep):
    require_manage(user, property_id)
    with db.transaction():
        row = db.fetch_one(
            """
            SELECT rep.message_id, m.channel_id FROM message_reports rep
            JOIN messages m ON m.message_id = rep.message_id
            JOIN channels c ON c.channel_id = m.channel_id
            WHERE rep.report_id = %s AND c.property_id = %s
            """,
            (report_id, property_id),
        )
        if row is None:
            raise not_found("Скаргу не знайдено")
        status = "resolved" if payload.delete_message else "dismissed"
        # Закриваємо всі скарги на це повідомлення одразу.
        db.execute(
            "UPDATE message_reports SET status = %s, resolved_by = %s, resolved_at = now() "
            "WHERE message_id = %s AND status = 'open'",
            (status, user.user_id, row["message_id"]),
        )
        if payload.delete_message:
            db.execute(
                "UPDATE messages SET deleted_at = now(), deleted_by = %s WHERE message_id = %s "
                "AND deleted_at IS NULL",
                (user.user_id, row["message_id"]),
            )
            audit(user.user_id, property_id, "moderate_delete", "message", row["message_id"])
    if payload.delete_message:
        hub.publish(row["channel_id"], {"type": "deleted", "message_id": row["message_id"]})


@router.websocket("/chat/ws")
async def chat_socket(ws: WebSocket, token: str = "", property_id: int | None = None):
    """Клієнт підключається з токеном сесії й отримує нові повідомлення своїх каналів."""
    await ws.accept()

    def authorize():
        session = db.fetch_one(
            "SELECT user_id FROM api_sessions WHERE token_hash = %s AND revoked_at IS NULL "
            "AND expires_at > now()",
            (token_hash(token),),
        )
        if session is None:
            return None
        user = load_user(session["user_id"])
        if user is None:
            return None
        with db.transaction():
            pid = member_property_id(user, property_id)
            return set(accessible_channel_ids(user, pid))

    try:
        channel_ids = await asyncio.to_thread(authorize)
    except Exception:
        channel_ids = None
    if not channel_ids:
        await ws.close(code=4401)
        return
    await hub.connect(ws, channel_ids)
    try:
        while True:
            # Клієнт може надсилати "ping"; інший вхідний трафік ігноруємо.
            if await ws.receive_text() == "ping":
                await ws.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(ws)

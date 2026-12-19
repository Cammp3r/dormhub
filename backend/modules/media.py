"""Завантаження та віддача файлів (фото, скан-копії документів).

Файли зберігаються на диску під випадковим ключем; тип перевіряється за
вмістом, а не за розширенням. Посилання непередбачуване (128 біт).
"""
import secrets

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials

from backend import database as db
from backend.common import media_url
from backend.config import settings
from backend.deps import CurrentUserDep, current_user

router = APIRouter(prefix="/api/media", tags=["media"])

SIGNATURES = [
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"%PDF-", "application/pdf", ".pdf"),
]


def _detect(head: bytes) -> tuple[str, str] | None:
    for signature, mime, ext in SIGNATURES:
        if head.startswith(signature):
            return mime, ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None


def store_bytes(data: bytes, original_name: str, uploaded_by: int | None) -> dict:
    detected = _detect(data[:16])
    if detected is None:
        raise HTTPException(415, "Підтримуються лише JPG, PNG, WEBP та PDF")
    mime, ext = detected
    key = secrets.token_hex(16) + ext
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    (settings.upload_dir / key).write_bytes(data)
    media_id = db.fetch_val(
        """
        INSERT INTO media (storage_key, original_name, mime, size_bytes, uploaded_by)
        VALUES (%s, %s, %s, %s, %s) RETURNING media_id
        """,
        (key, original_name[:200], mime, len(data), uploaded_by),
    )
    return {"media_id": media_id, "url": media_url(key), "mime": mime, "original_name": original_name}


@router.post("", status_code=201)
async def upload(file: UploadFile, user: CurrentUserDep):
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Файл більший за {settings.max_upload_mb} МБ")
    if not data:
        raise HTTPException(422, "Порожній файл")
    return store_bytes(data, file.filename or "", user.user_id)


# Документи заявок містять персональні дані: їх бачать лише автор і персонал.
PRIVATE_OWNER_TYPES = {"application"}


def _can_read_private(row: dict, request: Request) -> bool:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return False
    try:
        user = current_user(request, HTTPAuthorizationCredentials(scheme="Bearer", credentials=auth[7:]))
    except HTTPException:
        return False
    if row["uploaded_by"] == user.user_id:
        return True
    if row["owner_type"] == "application":
        property_id = db.fetch_val(
            "SELECT property_id FROM housing_applications WHERE application_id = %s",
            (row["owner_id"],),
        )
        return property_id is not None and user.can_manage(property_id)
    return False


@router.get("/{storage_key}")
def serve(storage_key: str, request: Request):
    if not storage_key.replace(".", "").isalnum() or len(storage_key) > 40:
        raise HTTPException(404, "Файл не знайдено")
    row = db.fetch_one(
        "SELECT mime, owner_type, owner_id, uploaded_by FROM media WHERE storage_key = %s",
        (storage_key,),
    )
    path = settings.upload_dir / storage_key
    if row is None or not path.is_file():
        raise HTTPException(404, "Файл не знайдено")
    if row["owner_type"] in PRIVATE_OWNER_TYPES and not _can_read_private(row, request):
        raise HTTPException(404, "Файл не знайдено")
    return FileResponse(
        path, media_type=row["mime"], headers={"Cache-Control": "private, max-age=86400"}
    )


def attach(media_ids: list[int], owner_type: str, owner_id: int, user_id: int) -> None:
    """Прив'язує щойно завантажені користувачем файли до сутності."""
    if not media_ids:
        return
    updated = db.execute(
        """
        UPDATE media SET owner_type = %s, owner_id = %s
        WHERE media_id = ANY(%s) AND uploaded_by = %s AND owner_type IS NULL
        """,
        (owner_type, owner_id, list(media_ids), user_id),
    )
    if updated != len(set(media_ids)):
        raise ValueError("Деякі файли не знайдено або вони вже використані")


def media_for(owner_type: str, owner_ids: list[int]) -> dict[int, list[dict]]:
    if not owner_ids:
        return {}
    rows = db.fetch_all(
        """
        SELECT media_id, owner_id, storage_key, mime, original_name FROM media
        WHERE owner_type = %s AND owner_id = ANY(%s) ORDER BY media_id
        """,
        (owner_type, list(owner_ids)),
    )
    result: dict[int, list[dict]] = {}
    for row in rows:
        result.setdefault(row["owner_id"], []).append(
            {
                "media_id": row["media_id"],
                "url": media_url(row["storage_key"]),
                "mime": row["mime"],
                "original_name": row["original_name"],
            }
        )
    return result

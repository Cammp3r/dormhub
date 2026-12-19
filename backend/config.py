"""Налаштування застосунку зі змінних середовища (.env у корені проєкту)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env(name: str, default: str) -> str:
    """Порожнє значення в .env означає «за замовчуванням»."""
    return os.environ.get(name) or default


def _list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in _env(name, default).split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = _env("APP_NAME", "Гуртом")
    app_url: str = _env("APP_URL", "http://localhost:5173")
    db_host: str = _env("DB_HOST", "127.0.0.1")
    db_port: int = int(_env("DB_PORT", "5432"))
    db_name: str = _env("DB_NAME", "gurtom")
    db_user: str = _env("DB_USER", "postgres")
    db_password: str = _env("DB_PASSWORD", "")
    db_pool_max: int = int(_env("DB_POOL_MAX", "10"))
    session_ttl_hours: int = int(_env("API_SESSION_TTL_HOURS", "168"))
    upload_dir: Path = Path(_env("UPLOAD_DIR", str(ROOT_DIR / "uploads")))
    max_upload_mb: int = int(_env("MAX_UPLOAD_MB", "8"))
    cors_origins: list[str] = field(
        default_factory=lambda: _list(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
    )
    demo_mode: bool = _bool("DEMO_MODE", False)
    smtp_host: str = _env("SMTP_HOST", "")
    smtp_port: int = int(_env("SMTP_PORT", "25"))
    smtp_user: str = _env("SMTP_USER", "")
    smtp_password: str = _env("SMTP_PASSWORD", "")
    smtp_from: str = _env("SMTP_FROM", "noreply@gurtom.local")
    alerts_api_token: str = _env("ALERTS_API_TOKEN", "")
    timezone: str = "Europe/Kyiv"


settings = Settings()

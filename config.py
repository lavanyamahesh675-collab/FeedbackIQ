"""Environment-driven configuration for FeedbackIQ."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _resolve_sqlite_uri() -> str:
    """Resolve SQLite URI cleanly for local dev and Render persistent disks."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        if database_url.startswith("postgres://"):
            return database_url.replace("postgres://", "postgresql://", 1)
        return database_url

    sqlite_path = os.getenv("SQLITE_PATH", "").strip()
    if not sqlite_path:
        if os.getenv("VERCEL"):
            sqlite_path = "/tmp/feedbackiq.db"
        else:
            sqlite_path = "feedbackiq.db"
    path_obj = Path(sqlite_path)
    if not path_obj.is_absolute():
        path_obj = BASE_DIR / path_obj
    path_obj.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{path_obj.as_posix()}"


def _is_placeholder(value: str) -> bool:
    if not value:
        return True
    lowered = value.strip().lower()
    return (
        lowered.startswith("your_")
        or lowered.startswith("replace-with-")
        or lowered in {"changeme", "placeholder", "xxx", "none"}
    )


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or os.urandom(32).hex()
    FLASK_ENV = os.getenv("FLASK_ENV", "production")
    DEBUG = FLASK_ENV == "development" and os.getenv("FLASK_DEBUG", "0") == "1"

    SQLALCHEMY_DATABASE_URI = _resolve_sqlite_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"check_same_thread": False}} if SQLALCHEMY_DATABASE_URI.startswith("sqlite") else {}

    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH_MB", "10")) * 1024 * 1024

    # Groq configuration (never hardcoded)
    _RAW_GROQ_KEY = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_API_KEY = "" if _is_placeholder(_RAW_GROQ_KEY) else _RAW_GROQ_KEY
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip() or "llama-3.3-70b-versatile"

    # Hindsight Cloud configuration (never hardcoded)
    _RAW_HINDSIGHT_KEY = os.getenv("HINDSIGHT_API_KEY", "").strip()
    HINDSIGHT_API_KEY = "" if _is_placeholder(_RAW_HINDSIGHT_KEY) else _RAW_HINDSIGHT_KEY
    HINDSIGHT_BASE_URL = (
        os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io").strip().rstrip("/")
        or "https://api.hindsight.vectorize.io"
    )
    HINDSIGHT_BANK_ID = (
        os.getenv("HINDSIGHT_BANK_ID", "feedbackiq-product-memory").strip()
        or "feedbackiq-product-memory"
    )

    @classmethod
    def service_status(cls) -> dict:
        return {
            "groq_configured": bool(cls.GROQ_API_KEY),
            "groq_model": cls.GROQ_MODEL,
            "hindsight_configured": bool(cls.HINDSIGHT_API_KEY),
            "hindsight_base_url": cls.HINDSIGHT_BASE_URL,
            "hindsight_bank_id": cls.HINDSIGHT_BANK_ID,
            "database_backend": "sqlite" if cls.SQLALCHEMY_DATABASE_URI.startswith("sqlite") else "sql",
        }

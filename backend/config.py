import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR.parent / ".env")

INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)


def sqlite_uri():
    raw = os.environ.get("DATABASE_URL", "").strip()
    # Relative sqlite:///instance/emp.db only works if cwd is backend/.
    # Always pin SQLite to backend/instance/emp.db so Flask, Celery, and tests share one file.
    if (not raw) or raw in ("sqlite:///instance/emp.db", "sqlite:///emp.db"):
        return "sqlite:///" + str(INSTANCE_DIR / "emp.db")
    if raw.startswith("sqlite:///") and not raw.startswith("sqlite:////"):
        rest = raw[len("sqlite:///"):]
        path = Path(rest)
        if not path.is_absolute():
            return "sqlite:///" + str((INSTANCE_DIR / path.name).resolve())
    return raw or ("sqlite:///" + str(INSTANCE_DIR / "emp.db"))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = sqlite_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    TOKEN_MAX_AGE_SECONDS = int(os.environ.get("TOKEN_MAX_AGE_SECONDS", "86400"))
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@emp.local")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
    REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
    SEED_DEMO = os.environ.get("SEED_DEMO", "0") == "1"
    ALLOW_MANUAL_EXAMINERS = os.environ.get("ALLOW_MANUAL_EXAMINERS", "0") == "1"
    CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "120"))
    EXPORT_DIR = Path(os.environ.get("EXPORT_DIR") or INSTANCE_DIR / "exports").resolve()
    REPORT_DIR = Path(os.environ.get("REPORT_DIR") or INSTANCE_DIR / "reports").resolve()
    LOG_DIR = Path(os.environ.get("LOG_DIR") or INSTANCE_DIR / "logs").resolve()
    REMINDER_WEBHOOK_URL = os.environ.get("REMINDER_WEBHOOK_URL", "")
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("SMTP_USER", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    SMTP_FROM = os.environ.get("SMTP_FROM", "emp@localhost")
    ADMIN_NOTIFY_EMAIL = os.environ.get("ADMIN_NOTIFY_EMAIL", "")

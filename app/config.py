import ssl
import os
from pathlib import Path
from urllib.parse import quote_plus
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def boolean_env(name, default=False):
    return os.environ.get(name, str(default)).lower() in {"true", "1", "yes"}


def database_url():
    """Find the database address from whichever setting the host provides.

    1. DATABASE_URL (mysql://... is converted to the mysql+pymysql:// form this app needs).
    2. MYSQL_HOST / MYSQL_PORT / MYSQL_DATABASE / MYSQL_USER / MYSQL_PASSWORD (RamNaym Cloud style).
    3. A local development default.
    """
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        for prefix in ("mysql://", "mariadb://"):
            if url.startswith(prefix):
                url = "mysql+pymysql://" + url[len(prefix):]
        if url.startswith("mysql+pymysql://") and "charset=" not in url:
            url += ("&" if "?" in url else "?") + "charset=utf8mb4"
        return url
    host = os.environ.get("MYSQL_HOST", "").strip()
    if host:
        user = quote_plus(os.environ.get("MYSQL_USER", ""))
        password = quote_plus(os.environ.get("MYSQL_PASSWORD", ""))
        port = os.environ.get("MYSQL_PORT", "3306").strip() or "3306"
        name = os.environ.get("MYSQL_DATABASE", "").strip()
        return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"
    return "mysql+pymysql://findit:findit@127.0.0.1:3306/findit?charset=utf8mb4"


def engine_options():
    options = {"pool_pre_ping": True, "pool_recycle": 280}
    if boolean_env("MYSQL_TLS"):
        options["connect_args"] = {"ssl": ssl.create_default_context()}
    return options


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-key-change-before-deploying")
    SQLALCHEMY_DATABASE_URI = database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = engine_options()
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024
    UPLOAD_STORAGE = os.getenv("UPLOAD_STORAGE", "local")
    UPLOAD_ROOT = str(ROOT / "instance" / "uploads")
    ALLOWED_STUDENT_EMAIL_DOMAINS = tuple(
        d.strip().lower().lstrip("@")
        for d in os.getenv("ALLOWED_STUDENT_EMAIL_DOMAINS", "student.example.edu").split(",")
        if d.strip()
    )
    MAIL_MODE = os.getenv("MAIL_MODE", "console").lower()
    MAIL_FROM = os.getenv("MAIL_FROM", "no-reply@findit.local")
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_USE_TLS = boolean_env("SMTP_USE_TLS", True)
    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
    BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
    MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "FindIt")
    # Set to true when the host puts the app behind an HTTPS proxy (most hosts do).
    TRUST_PROXY = boolean_env("TRUST_PROXY")
    # Create any missing tables when the app starts (for hosts without a terminal at first boot).
    AUTO_CREATE_TABLES = boolean_env("AUTO_CREATE_TABLES")
    # scrypt is strongest but needs ~32 MB per hash. On small hosts use: pbkdf2:sha256:600000
    PASSWORD_HASH_METHOD = os.getenv("PASSWORD_HASH_METHOD", "scrypt")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = boolean_env("COOKIE_SECURE")
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = boolean_env("COOKIE_SECURE")
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 7
    DEBUG = boolean_env("FLASK_DEBUG")

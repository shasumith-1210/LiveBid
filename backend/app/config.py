import os
from dotenv import load_dotenv
from datetime import timedelta

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Anti-sniping protection
    ANTI_SNIPE_TRIGGER_SECONDS = int(
        os.getenv("ANTI_SNIPE_TRIGGER_SECONDS", "30")
    )
    ANTI_SNIPE_EXTENSION_SECONDS = int(
        os.getenv("ANTI_SNIPE_EXTENSION_SECONDS", "120")
    )
    ANTI_SNIPE_MAX_TOTAL_EXTENSION_SECONDS = int(
        os.getenv("ANTI_SNIPE_MAX_TOTAL_EXTENSION_SECONDS", "600")
    )

    # Redis configuration
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    RATELIMIT_STORAGE_URI = (
        os.getenv("RATELIMIT_STORAGE_URI") or REDIS_URL
    )

    UPLOAD_DIR = os.getenv("UPLOAD_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "uploads",
    )
    MAX_CONTENT_LENGTH = 3 * 1024 * 1024
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    REFRESH_REUSE_GRACE_SECONDS = 10
    REFRESH_COOKIE_SECURE = (
        os.getenv("REFRESH_COOKIE_SECURE", "true").lower() != "false"
    )

    FRONTEND_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "FRONTEND_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]

    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")

    MAIL_SERVER = os.getenv("MAIL_SERVER")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER") or MAIL_USERNAME
    MAIL_TIMEOUT = 10
    MAIL_SUPPRESS_SEND = os.getenv("MAIL_SUPPRESS_SEND", "false").lower() == "true"

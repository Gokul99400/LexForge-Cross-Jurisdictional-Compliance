from functools import lru_cache
from pathlib import PurePosixPath
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    APP_NAME: str = "LexForge API"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"

    DATABASE_URL: str = Field(..., min_length=1)
    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = "HS256"

    # Single configured bootstrap Admin email (never hardcoded)
    ADMIN_EMAIL: str | None = None

    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=120)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=14, ge=1, le=90)
    SESSION_REFRESH_EXPIRE_HOURS: int = Field(default=12, ge=1, le=72)
    RESET_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=120)

    # Email OTP verification settings
    OTP_HMAC_SECRET_KEY: str | None = None
    OTP_EXPIRE_MINUTES: int = Field(default=5, ge=1, le=30)
    OTP_MAX_ATTEMPTS: int = Field(default=5, ge=1, le=10)
    OTP_RESEND_COOLDOWN_SECONDS: int = Field(default=60, ge=10, le=300)
    OTP_RESEND_MAX_PER_HOUR: int = Field(default=3, ge=1, le=10)
    OTP_VERIFY_RATE_LIMIT_MAX_ATTEMPTS: int = 12
    OTP_VERIFY_RATE_LIMIT_WINDOW_SECONDS: int = 300

    FRONTEND_ORIGIN: str = "http://localhost:5173"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    ACCESS_COOKIE_NAME: str = "lexforge_access_token"
    REFRESH_COOKIE_NAME: str = "lexforge_refresh_token"
    CSRF_COOKIE_NAME: str = "lexforge_csrf_token"
    CSRF_HEADER_NAME: str = "X-CSRF-Token"

    # Email configuration
    EMAIL_PROVIDER: Literal["smtp", "mailpit", "resend", "dev_mailbox"] = "dev_mailbox"
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_USE_TLS: bool = False
    RESEND_API_KEY: str | None = None
    EMAIL_FROM: str = "LexForge Security <no-reply@lexforge.local>"

    DEV_MAILBOX_DIR: str = ".dev_mailbox"
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    RAG_TOP_K: int = Field(default=8, ge=1, le=40)
    RAG_CANDIDATE_LIMIT: int = Field(default=40, ge=1, le=100)
    RAG_RRF_K: int = Field(default=60, ge=1, le=200)
    RAG_KEYWORD_WEIGHT: float = Field(default=1.0, ge=0.1, le=5.0)
    RAG_VECTOR_WEIGHT: float = Field(default=1.0, ge=0.1, le=5.0)
    RAG_MIN_COSINE_SIMILARITY: float = Field(default=0.25, ge=0.0, le=1.0)
    CHAT_RATE_LIMIT_MAX_REQUESTS: int = Field(default=20, ge=1, le=500)
    CHAT_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1, le=3600)
    DOCUMENT_UPLOAD_RATE_LIMIT_MAX_REQUESTS: int = Field(default=8, ge=1, le=100)
    DOCUMENT_UPLOAD_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=1, le=3600)
    LEGAL_DOCUMENT_MAX_BYTES: int = Field(default=20 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    LEGAL_DOCUMENT_MAX_BATCH_BYTES: int = Field(default=100 * 1024 * 1024, ge=1024 * 1024, le=500 * 1024 * 1024)
    LEGAL_DOCUMENT_MAX_BATCH_FILES: int = Field(default=10, ge=1, le=50)
    LEGAL_DOCUMENT_STORAGE_DIR: str = "private_documents"

    # Rate limiting defaults
    LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = 8
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300
    REGISTER_RATE_LIMIT_MAX_ATTEMPTS: int = 10
    REGISTER_RATE_LIMIT_WINDOW_SECONDS: int = 300
    FORGOT_PASSWORD_RATE_LIMIT_MAX_ATTEMPTS: int = 5
    FORGOT_PASSWORD_RATE_LIMIT_WINDOW_SECONDS: int = 300

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def reject_placeholder_secret(cls, value: str) -> str:
        lowered = value.strip().lower()
        if (
            lowered.startswith(("replace", "generate", "your_", "placeholder"))
            or lowered in {"secret", "changeme", "dev-secret"}
        ):
            raise ValueError("JWT_SECRET_KEY must be set to a strong, non-placeholder secret.")
        return value

    @field_validator("ADMIN_EMAIL")
    @classmethod
    def normalize_admin_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        return cleaned or None

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.FRONTEND_ORIGIN.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"

    @property
    def otp_hmac_secret(self) -> str:
        return self.OTP_HMAC_SECRET_KEY or self.JWT_SECRET_KEY

    @property
    def sqlalchemy_database_url(self) -> str:
        """Use the installed psycopg v3 driver for provider-issued PostgreSQL URLs."""
        if self.DATABASE_URL.startswith("postgres://"):
            return self.DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
        if self.DATABASE_URL.startswith("postgresql://"):
            return self.DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
        return self.DATABASE_URL

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        if not self.is_production:
            return self

        origins = self.allowed_origins
        if not origins or any(
            urlsplit(origin).scheme != "https"
            or not urlsplit(origin).hostname
            or "*" in urlsplit(origin).hostname
            or urlsplit(origin).username
            or urlsplit(origin).password
            or urlsplit(origin).path
            or urlsplit(origin).query
            or urlsplit(origin).fragment
            for origin in origins
        ):
            raise ValueError("Production FRONTEND_ORIGIN must contain only explicit HTTPS origins.")
        if not self.COOKIE_SECURE or self.COOKIE_SAMESITE != "none":
            raise ValueError("Production cookies require COOKIE_SECURE=true and COOKIE_SAMESITE=none.")

        database = urlsplit(self.DATABASE_URL.replace("postgres://", "postgresql://", 1))
        if database.scheme not in {"postgresql", "postgresql+psycopg"} or database.hostname in {
            None,
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            raise ValueError("Production DATABASE_URL must point to a remote PostgreSQL service.")

        storage_path = PurePosixPath(self.LEGAL_DOCUMENT_STORAGE_DIR)
        if not storage_path.is_absolute() or not storage_path.is_relative_to(PurePosixPath("/var/data")):
            raise ValueError("Production legal-document storage must be beneath the Render persistent disk mount.")
        if self.EMAIL_PROVIDER in {"dev_mailbox", "mailpit"}:
            raise ValueError("Production EMAIL_PROVIDER must use a real email delivery service.")
        if self.EMAIL_PROVIDER == "resend" and not self.RESEND_API_KEY:
            raise ValueError("Production Resend email delivery requires RESEND_API_KEY.")
        if self.EMAIL_PROVIDER == "smtp" and (
            self.SMTP_HOST.lower() in {"localhost", "127.0.0.1"}
            or not (self.SMTP_USE_TLS or self.SMTP_PORT == 465)
            or not self.SMTP_USERNAME
            or not self.SMTP_PASSWORD
        ):
            raise ValueError("Production SMTP requires a remote host, TLS, and configured credentials.")
        if not self.ADMIN_EMAIL:
            raise ValueError("Production ADMIN_EMAIL must be configured.")
        if (
            not self.OTP_HMAC_SECRET_KEY
            or len(self.OTP_HMAC_SECRET_KEY) < 32
            or self.OTP_HMAC_SECRET_KEY == self.JWT_SECRET_KEY
            or self.OTP_HMAC_SECRET_KEY.lower().startswith(("replace", "generate", "your_", "placeholder"))
        ):
            raise ValueError("Production requires a dedicated OTP_HMAC_SECRET_KEY.")
        if not self.GEMINI_API_KEY or self.GEMINI_API_KEY.lower().startswith(("replace", "generate", "your_", "placeholder")):
            raise ValueError("Production GEMINI_API_KEY must be configured for the legal assistant.")
        if self.EMAIL_PROVIDER == "resend" and self.RESEND_API_KEY and self.RESEND_API_KEY.lower().startswith(
            ("replace", "generate", "your_", "placeholder")
        ):
            raise ValueError("Production RESEND_API_KEY must contain a configured provider key.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

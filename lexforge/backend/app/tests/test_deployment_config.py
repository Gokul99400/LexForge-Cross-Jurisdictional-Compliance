import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.config import Settings


def _production_settings(**overrides) -> Settings:
    values = {
        "APP_ENV": "production",
        "DATABASE_URL": "postgresql://lexforge:placeholder@postgres.internal:5432/lexforge",
        "JWT_SECRET_KEY": "j" * 64,
        "OTP_HMAC_SECRET_KEY": "o" * 64,
        "ADMIN_EMAIL": "admin@example.org",
        "FRONTEND_ORIGIN": "https://lexforge.example.org",
        "COOKIE_SECURE": True,
        "COOKIE_SAMESITE": "none",
        "EMAIL_PROVIDER": "resend",
        "RESEND_API_KEY": "test-provider-key",
        "EMAIL_FROM": "LexForge <security@example.org>",
        "GEMINI_API_KEY": "test-gemini-key",
        "LEGAL_DOCUMENT_STORAGE_DIR": "/var/data/lexforge-documents",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_provider_postgres_url_uses_installed_psycopg_v3_driver():
    settings = _production_settings()
    assert settings.sqlalchemy_database_url == (
        "postgresql+psycopg://lexforge:placeholder@postgres.internal:5432/lexforge"
    )


@pytest.mark.parametrize(
    ("override", "value"),
    [
        ("FRONTEND_ORIGIN", "http://lexforge.example.org"),
        ("FRONTEND_ORIGIN", "https://*.vercel.app"),
        ("DATABASE_URL", "postgresql://user:password@localhost:5432/lexforge"),
        ("COOKIE_SECURE", False),
        ("LEGAL_DOCUMENT_STORAGE_DIR", "/tmp/lexforge-documents"),
        ("GEMINI_API_KEY", None),
    ],
)
def test_production_settings_reject_insecure_or_nonpersistent_configuration(override, value):
    with pytest.raises(ValidationError):
        _production_settings(**{override: value})


def test_configuration_errors_do_not_render_secret_values():
    with pytest.raises(ValidationError) as error:
        _production_settings(GEMINI_API_KEY=None)
    assert "test-provider-key" not in str(error.value)
    assert "j" * 64 not in str(error.value)


def test_health_endpoint_checks_postgresql(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "lexforge-api", "database": "ok"}


def test_health_endpoint_does_not_expose_database_errors(client, monkeypatch):
    class UnavailableSession:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def execute(self, *_args):
            raise OperationalError("SELECT 1", {}, RuntimeError("sensitive connection detail"))

    monkeypatch.setattr("app.main.SessionLocal", UnavailableSession)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"detail": "Service temporarily unavailable."}

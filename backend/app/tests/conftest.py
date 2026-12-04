import os
from pathlib import Path
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

_TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://lexforge:lexforge_dev_password@localhost:5432/lexforge_test",
)
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = _TEST_DB_URL
os.environ["JWT_SECRET_KEY"] = "test-only-ephemeral-secret-key-at-least-32-chars-long"
os.environ["ADMIN_EMAIL"] = "security-admin@medibridge.example"
os.environ["EMAIL_PROVIDER"] = "smtp"
os.environ["FRONTEND_ORIGIN"] = "http://localhost:5173"
os.environ["COOKIE_SECURE"] = "false"
os.environ["COOKIE_SAMESITE"] = "lax"
os.environ["DEV_MAILBOX_DIR"] = str(Path(tempfile.gettempdir()) / "lexforge_test_mailbox")

from app.config import get_settings  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.database.base import Base, ensure_pgvector_extension  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
from app.models.audit_log import ApprovalAuditLog  # noqa: E402
from app.models.chat import ChatConversation, ChatMessage  # noqa: E402
from app.models.email_log import EmailDeliveryLog  # noqa: E402
from app.models.email_verification_code import EmailVerificationCode  # noqa: E402
from app.models.legal_corpus import (  # noqa: E402
    DocumentProcessingJob,
    LegalDocument,
    LegalDocumentAuditLog,
    LegalProvision,
)
from app.models.password_reset import PasswordResetToken  # noqa: E402
from app.models.refresh_session import RefreshSession  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services import email_service  # noqa: E402

get_settings.cache_clear()

test_engine = create_engine(_TEST_DB_URL, pool_pre_ping=True, future=True)
TestingSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False)

TEST_TABLES = [
    User.__table__,
    PasswordResetToken.__table__,
    RefreshSession.__table__,
    ApprovalAuditLog.__table__,
    EmailDeliveryLog.__table__,
    EmailVerificationCode.__table__,
    ChatConversation.__table__,
    ChatMessage.__table__,
    LegalDocument.__table__,
    LegalProvision.__table__,
    DocumentProcessingJob.__table__,
    LegalDocumentAuditLog.__table__,
]


@pytest.fixture(scope="session", autouse=True)
def setup_test_schema():
    if event.contains(Base.metadata, "before_create", ensure_pgvector_extension):
        event.remove(Base.metadata, "before_create", ensure_pgvector_extension)
    with test_engine.begin() as conn:
        ensure_pgvector_extension(Base.metadata, conn)
    Base.metadata.drop_all(bind=test_engine, tables=TEST_TABLES)
    Base.metadata.create_all(bind=test_engine, tables=TEST_TABLES)
    yield
    Base.metadata.drop_all(bind=test_engine, tables=TEST_TABLES)


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    rate_limiter.clear_all()
    sent_emails = []

    def fake_dispatch(*, recipient, email_type, subject, text_body, html_body, settings):
        msg_id = f"mock-msg-{len(sent_emails) + 1}"
        sent_emails.append(
            {
                "id": msg_id,
                "recipient": recipient,
                "email_type": email_type,
                "subject": subject,
                "text_body": text_body,
                "html_body": html_body,
            }
        )
        return msg_id

    monkeypatch.setattr(email_service, "_dispatch_message", fake_dispatch)

    with test_engine.begin() as conn:
        for table in reversed(TEST_TABLES):
            conn.execute(table.delete())
    yield sent_emails


@pytest.fixture()
def sent_emails(reset_state):
    return reset_state


@pytest.fixture()
def db_session():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()

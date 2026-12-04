from sqlalchemy import select

from app import cli
from app.config import get_settings
from app.models.audit_log import ApprovalAuditLog
from app.models.email_log import EmailDeliveryLog
from app.models.user import AccountStatus, User, UserRole
from app.services import email_service
from app.tests.conftest import TestingSessionLocal
from app.tests.test_auth import create_approved_user, login_user, register_user
from app.tests.test_otp import extract_otp


def test_email_delivery_failure_keeps_pending_and_supports_admin_retry(client, db_session, monkeypatch, sent_emails):
    create_approved_user(db_session, email="security-admin@medibridge.example", role=UserRole.ADMIN, is_primary_admin=True)

    # Registration sends OTP successfully
    reg = register_user(client, email="mailfail@medibridge.example")
    assert reg.status_code == 201
    otp_code = extract_otp(sent_emails[-1])

    # Simulate SMTP outage during post-verification Admin notification
    def failing_dispatch(**_kwargs):
        raise ConnectionError("SMTP connection refused")

    monkeypatch.setattr(email_service, "_dispatch_message", failing_dispatch)

    verify_resp = client.post("/api/auth/verify-email", json={"email": "mailfail@medibridge.example", "otp": otp_code})
    assert verify_resp.status_code == 200
    body = verify_resp.json()
    assert body["user"]["account_status"] == "PENDING_APPROVAL"
    assert body["user"]["email_verified"] is True
    assert body["admin_notified"] is False
    assert "failed to deliver" in body["message"].lower()

    failed_log = db_session.execute(
        select(EmailDeliveryLog).where(EmailDeliveryLog.email_type == "ADMIN_APPROVAL_REQUEST")
    ).scalar_one()
    assert failed_log.delivery_status == "FAILED"
    assert "SMTP connection refused" in (failed_log.error_message or "")

    # Restore transport and retry via Admin endpoint
    monkeypatch.setattr(email_service, "_dispatch_message", lambda **_kw: "recovered-msg-1")
    assert login_user(client, "security-admin@medibridge.example").status_code == 200
    settings = get_settings()
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    retry_resp = client.post(
        f"/api/admin/email-logs/{failed_log.id}/retry",
        headers={settings.CSRF_HEADER_NAME: csrf},
    )
    assert retry_resp.status_code == 200
    assert retry_resp.json()["delivery_status"] == "SENT"
    assert retry_resp.json()["retry_count"] == 1


def test_cli_create_admin_requires_env_and_prevents_duplicates(db_session, monkeypatch):
    monkeypatch.setattr(cli, "SessionLocal", TestingSessionLocal)

    # Placeholder / missing ADMIN_EMAIL fails cleanly
    settings = get_settings()
    monkeypatch.setattr(settings, "ADMIN_EMAIL", None)
    assert cli.create_admin_command() == 1

    # Valid ADMIN_EMAIL bootstraps first Admin
    monkeypatch.setattr(settings, "ADMIN_EMAIL", "bootstrap-admin@medibridge.example")
    inputs = iter(["Primary Security Admin", "MediBridge Healthcare"])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(inputs))
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt="": "Bootstrap!2026Secure")

    assert cli.create_admin_command() == 0
    created = db_session.execute(select(User).where(User.email == "bootstrap-admin@medibridge.example")).scalar_one()
    assert created.role == UserRole.ADMIN
    assert created.account_status == AccountStatus.APPROVED
    assert created.is_primary_admin is True

    # Second run is blocked
    assert cli.create_admin_command() == 1


def test_cli_promote_admin_preserves_existing_account_and_audits_recovery(db_session, monkeypatch):
    target = create_approved_user(db_session, email="recover-existing@medibridge.example")
    target.email_verified = True
    db_session.commit()
    existing_hash = target.password_hash
    monkeypatch.setattr(cli, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr("builtins.input", lambda _prompt="": target.email)

    assert cli.main(["promote-admin", "--email", target.email, "--confirm"]) == 0
    db_session.refresh(target)
    assert target.role == UserRole.ADMIN
    assert target.is_primary_admin is True
    assert target.account_status == AccountStatus.APPROVED
    assert target.password_hash == existing_hash
    audit = db_session.execute(
        select(ApprovalAuditLog).where(ApprovalAuditLog.action == "CLI_PROMOTE_PRIMARY_ADMIN")
    ).scalar_one()
    assert audit.user_id == target.id
    assert "password hash" in audit.reason

    assert cli.main(["promote-admin", "--email", target.email, "--confirm"]) == 1


def test_cli_promote_admin_refuses_conflicting_primary_and_missing_confirmation(db_session, monkeypatch):
    target = create_approved_user(db_session, email="recover-conflict@medibridge.example")
    target.email_verified = True
    create_approved_user(
        db_session,
        email="current-primary@medibridge.example",
        role=UserRole.ADMIN,
        is_primary_admin=True,
    )
    db_session.commit()
    monkeypatch.setattr(cli, "SessionLocal", TestingSessionLocal)
    assert cli.main(["promote-admin", "--email", target.email, "--confirm"]) == 1
    assert cli.main(["promote-admin", "--email", target.email]) == 1
    db_session.refresh(target)
    assert target.role == UserRole.ANALYST
    assert target.is_primary_admin is False

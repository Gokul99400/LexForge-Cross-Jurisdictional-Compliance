import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import get_settings
from app.models.audit_log import ApprovalAuditLog
from app.models.email_log import EmailDeliveryLog
from app.models.email_verification_code import EmailVerificationCode
from app.models.user import AccountStatus, User, UserRole
from app.services import email_service
from app.tests.test_auth import VALID_PASSWORD, create_approved_user, login_user, register_user

OTP_CODE_RE = re.compile(r"\b(\d{6})\b")


def extract_otp(sent_email: dict) -> str:
    match = OTP_CODE_RE.search(sent_email["text_body"])
    assert match is not None, f"Could not find 6-digit OTP in email body: {sent_email['text_body']}"
    return match.group(1)


def _csrf_headers(client):
    settings = get_settings()
    return {settings.CSRF_HEADER_NAME: client.cookies.get(settings.CSRF_COOKIE_NAME)}


def test_correct_otp_verifies_email_and_triggers_admin_notification(client, db_session, sent_emails):
    reg = register_user(client, email="otp.ok@medibridge.example")
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["verification_email_sent"] is True
    assert reg_data["admin_notified"] is False
    assert reg_data["user"]["email_verified"] is False

    # Only the OTP email was sent at signup; Admin has NOT been notified yet
    assert len(sent_emails) == 1
    assert sent_emails[0]["email_type"] == "EMAIL_VERIFICATION_OTP"
    otp_code = extract_otp(sent_emails[0])

    # Verify OTP is stored as HMAC digest, never plaintext
    code_row = db_session.execute(select(EmailVerificationCode)).scalar_one()
    assert otp_code not in code_row.otp_digest
    assert len(code_row.otp_digest) == 64

    verify_resp = client.post(
        "/api/auth/verify-email",
        json={"email": "otp.ok@medibridge.example", "otp": otp_code},
    )
    assert verify_resp.status_code == 200
    v_data = verify_resp.json()
    assert v_data["user"]["email_verified"] is True
    assert v_data["user"]["account_status"] == "PENDING_APPROVAL"
    assert v_data["admin_notified"] is True
    assert otp_code not in str(v_data)

    # No session cookies issued by email verification
    settings = get_settings()
    assert settings.ACCESS_COOKIE_NAME not in client.cookies

    # Admin notification was sent ONLY after verification
    assert len(sent_emails) == 2
    assert sent_emails[1]["email_type"] == "ADMIN_APPROVAL_REQUEST"
    assert sent_emails[1]["subject"] == "New Verified LexForge Account Approval Request"
    assert sent_emails[1]["recipient"] == settings.ADMIN_EMAIL

    audit = db_session.execute(
        select(ApprovalAuditLog).where(
            ApprovalAuditLog.user_id == v_data["user"]["id"],
            ApprovalAuditLog.action == "EMAIL_VERIFIED",
        )
    ).scalar_one()
    assert audit.new_status == "PENDING_APPROVAL"


def test_incorrect_otp_rejected_and_five_wrong_attempts_invalidate_code(client, db_session, sent_emails):
    register_user(client, email="attempts@medibridge.example")
    correct_otp = extract_otp(sent_emails[0])
    wrong_otp = "000000" if correct_otp != "000000" else "999999"

    for attempt in range(4):
        resp = client.post(
            "/api/auth/verify-email",
            json={"email": "attempts@medibridge.example", "otp": wrong_otp},
        )
        assert resp.status_code == 400
        assert resp.json()["code"] == "OTP_INVALID"
        assert f"{4 - attempt}" in resp.json()["detail"]

    # 5th wrong attempt invalidates the code
    fifth = client.post(
        "/api/auth/verify-email",
        json={"email": "attempts@medibridge.example", "otp": wrong_otp},
    )
    assert fifth.status_code == 400
    assert fifth.json()["code"] == "OTP_MAX_ATTEMPTS"

    # Even the correct OTP is now rejected because the code was invalidated
    after_limit = client.post(
        "/api/auth/verify-email",
        json={"email": "attempts@medibridge.example", "otp": correct_otp},
    )
    assert after_limit.status_code == 400


def test_expired_otp_rejected(client, db_session, sent_emails):
    register_user(client, email="expired@medibridge.example")
    otp_code = extract_otp(sent_emails[0])

    code_row = db_session.execute(select(EmailVerificationCode)).scalar_one()
    code_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    db_session.commit()

    resp = client.post(
        "/api/auth/verify-email",
        json={"email": "expired@medibridge.example", "otp": otp_code},
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "OTP_EXPIRED"


def test_used_otp_cannot_be_reused(client, sent_emails):
    register_user(client, email="reuse@medibridge.example")
    otp_code = extract_otp(sent_emails[0])

    first = client.post("/api/auth/verify-email", json={"email": "reuse@medibridge.example", "otp": otp_code})
    assert first.status_code == 200

    second = client.post("/api/auth/verify-email", json={"email": "reuse@medibridge.example", "otp": otp_code})
    assert second.status_code == 400
    assert second.json()["code"] == "EMAIL_ALREADY_VERIFIED"


def test_resend_cooldown_and_new_otp_invalidates_old_otp(client, db_session, sent_emails):
    register_user(client, email="resend@medibridge.example")
    old_otp = extract_otp(sent_emails[0])

    # Immediate resend within 60s cooldown must be rejected
    blocked = client.post("/api/auth/resend-otp", json={"email": "resend@medibridge.example"})
    assert blocked.status_code == 429

    # Backdate creation time past 60s cooldown
    code_row = db_session.execute(select(EmailVerificationCode)).scalar_one()
    code_row.created_at = datetime.now(timezone.utc) - timedelta(seconds=65)
    db_session.commit()

    resend_resp = client.post("/api/auth/resend-otp", json={"email": "resend@medibridge.example"})
    assert resend_resp.status_code == 200
    assert resend_resp.json()["email_sent"] is True
    assert resend_resp.json()["cooldown_seconds"] == 60

    new_otp = extract_otp(sent_emails[-1])

    # Old OTP must no longer work
    old_attempt = client.post("/api/auth/verify-email", json={"email": "resend@medibridge.example", "otp": old_otp})
    assert old_attempt.status_code == 400

    # New OTP succeeds
    new_attempt = client.post("/api/auth/verify-email", json={"email": "resend@medibridge.example", "otp": new_otp})
    assert new_attempt.status_code == 200


def test_hourly_resend_limit_blocks_fourth_resend(client, db_session):
    register_user(client, email="hourly@medibridge.example")

    for _ in range(3):
        latest = db_session.execute(
            select(EmailVerificationCode).order_by(EmailVerificationCode.created_at.desc())
        ).scalars().first()
        latest.created_at = datetime.now(timezone.utc) - timedelta(seconds=65)
        db_session.commit()
        resp = client.post("/api/auth/resend-otp", json={"email": "hourly@medibridge.example"})
        assert resp.status_code == 200

    latest = db_session.execute(
        select(EmailVerificationCode).order_by(EmailVerificationCode.created_at.desc())
    ).scalars().first()
    latest.created_at = datetime.now(timezone.utc) - timedelta(seconds=65)
    db_session.commit()

    fourth = client.post("/api/auth/resend-otp", json={"email": "hourly@medibridge.example"})
    assert fourth.status_code == 429


def test_otp_email_failure_leaves_user_unverified_and_allows_retry(client, db_session, monkeypatch, sent_emails):
    def fail_dispatch(**_kwargs):
        raise ConnectionError("Mailpit unreachable")

    monkeypatch.setattr(email_service, "_dispatch_message", fail_dispatch)
    reg = register_user(client, email="otpfail@medibridge.example")
    # Never return 2xx success when OTP email dispatch fails
    assert reg.status_code == 502
    assert reg.json()["code"] == "OTP_EMAIL_DELIVERY_FAILED"
    assert reg.json()["verification_email_sent"] is False

    user = db_session.execute(select(User).where(User.email == "otpfail@medibridge.example")).scalar_one()
    assert user.email_verified is False
    assert user.account_status == AccountStatus.PENDING_APPROVAL

    failed_log = db_session.execute(
        select(EmailDeliveryLog).where(EmailDeliveryLog.email_type == "EMAIL_VERIFICATION_OTP")
    ).scalar_one()
    assert failed_log.delivery_status == "FAILED"

    # Resend also returns 502 while mail transport is still down
    resend_fail = client.post("/api/auth/resend-otp", json={"email": "otpfail@medibridge.example"})
    assert resend_fail.status_code == 502
    assert resend_fail.json()["code"] == "OTP_EMAIL_DELIVERY_FAILED"

    # Restore mail transport; user can immediately resend OTP because previous delivery failed
    def ok_dispatch(*, recipient, email_type, subject, text_body, html_body, settings):
        sent_emails.append({"email_type": email_type, "text_body": text_body, "recipient": recipient})
        return "recovered-otp-1"

    monkeypatch.setattr(email_service, "_dispatch_message", ok_dispatch)
    resend = client.post("/api/auth/resend-otp", json={"email": "otpfail@medibridge.example"})
    assert resend.status_code == 200
    assert resend.json()["email_sent"] is True


def test_dev_email_health_and_test_endpoints_disabled_outside_dev(client):
    assert client.get("/api/auth/dev/email-health").status_code == 404
    assert client.post("/api/auth/dev/email-test", json={"recipient": "check@medibridge.example"}).status_code == 404


def test_unverified_user_excluded_from_pending_approvals_and_cannot_be_approved(client, db_session):
    create_approved_user(db_session, email="security-admin@medibridge.example", role=UserRole.ADMIN, is_primary_admin=True)
    reg = register_user(client, email="unverified@medibridge.example")
    unverified_id = reg.json()["user"]["id"]

    assert login_user(client, "security-admin@medibridge.example").status_code == 200
    pending = client.get("/api/admin/approvals/pending")
    assert pending.status_code == 200
    assert pending.json()["total"] == 0
    assert pending.json()["summary"]["pending_requests"] == 0

    # Admin API must reject approving an unverified user
    approve = client.post(
        f"/api/admin/users/{unverified_id}/approve",
        headers=_csrf_headers(client),
    )
    assert approve.status_code == 400
    assert approve.json()["code"] == "EMAIL_NOT_VERIFIED"


def test_full_acceptance_sequence_register_otp_verify_admin_approve_login(client, db_session, sent_emails):
    # Bootstrap primary Admin
    create_approved_user(db_session, email="security-admin@medibridge.example", role=UserRole.ADMIN, is_primary_admin=True)

    # A & B: User registers -> OTP sent
    reg = register_user(client, email="acceptance@medibridge.example")
    assert reg.status_code == 201
    applicant_id = reg.json()["user"]["id"]
    otp_code = extract_otp(sent_emails[-1])

    # C: Incorrect OTP rejected
    wrong_otp = "000000" if otp_code != "000000" else "999999"
    bad = client.post("/api/auth/verify-email", json={"email": "acceptance@medibridge.example", "otp": wrong_otp})
    assert bad.status_code == 400

    # E: Correct OTP verifies email & notifies Admin
    ok = client.post("/api/auth/verify-email", json={"email": "acceptance@medibridge.example", "otp": otp_code})
    assert ok.status_code == 200
    assert ok.json()["user"]["email_verified"] is True
    assert sent_emails[-1]["email_type"] == "ADMIN_APPROVAL_REQUEST"

    # H: Verified pending user still cannot log in before Admin approval
    denied = login_user(client, "acceptance@medibridge.example", password=VALID_PASSWORD)
    assert denied.status_code == 403
    assert denied.json()["code"] == "ACCOUNT_PENDING_APPROVAL"

    # G & I & J: Admin sees verified user in Pending Approvals and approves
    assert login_user(client, "security-admin@medibridge.example").status_code == 200
    pending = client.get("/api/admin/approvals/pending")
    assert pending.status_code == 200
    assert pending.json()["items"][0]["id"] == applicant_id

    approve = client.post(f"/api/admin/users/{applicant_id}/approve", headers=_csrf_headers(client))
    assert approve.status_code == 200
    assert sent_emails[-1]["email_type"] == "ACCOUNT_APPROVED"
    assert sent_emails[-1]["recipient"] == "acceptance@medibridge.example"

    # K: Approved verified user logs in successfully and accesses dashboard APIs
    client.cookies.clear()
    login_ok = login_user(client, "acceptance@medibridge.example", password=VALID_PASSWORD)
    assert login_ok.status_code == 200
    assert client.get("/api/auth/me").status_code == 200

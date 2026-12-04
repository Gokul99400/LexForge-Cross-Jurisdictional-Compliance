from sqlalchemy import select

from app.config import get_settings
from app.models.audit_log import ApprovalAuditLog
from app.models.user import AccountStatus, User, UserRole
from app.tests.test_auth import VALID_PASSWORD, create_approved_user, login_user, register_user
from app.tests.test_otp import extract_otp


def _csrf_headers(client):
    settings = get_settings()
    return {settings.CSRF_HEADER_NAME: client.cookies.get(settings.CSRF_COOKIE_NAME)}


def test_end_to_end_admin_approval_and_suspension_lifecycle(client, db_session, sent_emails):
    # 1. Primary Admin exists (bootstrapped)
    create_approved_user(
        db_session,
        email="security-admin@medibridge.example",
        role=UserRole.ADMIN,
        is_primary_admin=True,
    )

    # 2. Analyst registers -> PENDING_APPROVAL + email OTP -> verifies OTP -> Admin email
    reg = register_user(client, email="new.analyst@medibridge.example")
    assert reg.status_code == 201
    applicant_id = reg.json()["user"]["id"]
    assert reg.json()["user"]["account_status"] == "PENDING_APPROVAL"
    assert sent_emails[-1]["email_type"] == "EMAIL_VERIFICATION_OTP"

    otp_code = extract_otp(sent_emails[-1])
    verify_resp = client.post("/api/auth/verify-email", json={"email": "new.analyst@medibridge.example", "otp": otp_code})
    assert verify_resp.status_code == 200
    assert sent_emails[-1]["email_type"] == "ADMIN_APPROVAL_REQUEST"

    # 3. Pending applicant denied login
    assert login_user(client, "new.analyst@medibridge.example").status_code == 403

    # 4. Admin logs in and views pending approvals
    assert login_user(client, "security-admin@medibridge.example").status_code == 200
    pending = client.get("/api/admin/approvals/pending")
    assert pending.status_code == 200
    assert pending.json()["summary"]["pending_requests"] == 1
    assert pending.json()["items"][0]["email"] == "new.analyst@medibridge.example"

    # 5. Admin approves applicant -> DB APPROVED + audit log + approval email
    approve_resp = client.post(
        f"/api/admin/users/{applicant_id}/approve",
        json={"reason": "Verified healthcare compliance analyst"},
        headers=_csrf_headers(client),
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["user"]["account_status"] == "APPROVED"
    assert approve_resp.json()["email_notified"] is True
    assert sent_emails[-1]["email_type"] == "ACCOUNT_APPROVED"
    assert sent_emails[-1]["recipient"] == "new.analyst@medibridge.example"

    audit = db_session.execute(
        select(ApprovalAuditLog).where(
            ApprovalAuditLog.user_id == applicant_id,
            ApprovalAuditLog.action == "APPROVE",
        )
    ).scalar_one()
    assert audit.previous_status == "PENDING_APPROVAL"
    assert audit.new_status == "APPROVED"

    # Admin logs out, then approved Analyst logs in and accesses dashboard/profile APIs
    assert client.post("/api/auth/logout", headers=_csrf_headers(client)).status_code == 200
    assert login_user(client, "new.analyst@medibridge.example").status_code == 200
    assert client.get("/api/auth/me").status_code == 200

    # Save Analyst refresh/CSRF cookies before Admin suspends them
    settings = get_settings()
    analyst_access = client.cookies.get(settings.ACCESS_COOKIE_NAME)
    analyst_refresh = client.cookies.get(settings.REFRESH_COOKIE_NAME)
    analyst_csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)

    # Admin logs in via separate client/session state and suspends Analyst
    client.cookies.clear()
    assert login_user(client, "security-admin@medibridge.example").status_code == 200
    suspend_resp = client.post(
        f"/api/admin/users/{applicant_id}/suspend",
        json={"reason": "Offboarding audit"},
        headers=_csrf_headers(client),
    )
    assert suspend_resp.status_code == 200
    assert suspend_resp.json()["user"]["account_status"] == "SUSPENDED"

    # Suspended Analyst's existing access token & refresh token must both fail!
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {analyst_access}"}).status_code == 403
    client.cookies.clear()
    client.cookies.set(settings.REFRESH_COOKIE_NAME, analyst_refresh)
    client.cookies.set(settings.CSRF_COOKIE_NAME, analyst_csrf)
    assert client.post("/api/auth/refresh", headers={settings.CSRF_HEADER_NAME: analyst_csrf}).status_code == 401

    # Suspended Analyst cannot log back in
    assert login_user(client, "new.analyst@medibridge.example").status_code == 403


def test_rejection_requires_reason_creates_audit_log_and_blocks_login(client, db_session, sent_emails):
    create_approved_user(db_session, email="security-admin@medibridge.example", role=UserRole.ADMIN, is_primary_admin=True)
    reg = register_user(client, email="reject.me@medibridge.example")
    applicant_id = reg.json()["user"]["id"]

    assert login_user(client, "security-admin@medibridge.example").status_code == 200

    # Missing or too-short reason rejected
    assert client.post(f"/api/admin/users/{applicant_id}/reject", json={"reason": ""}, headers=_csrf_headers(client)).status_code == 422

    # Valid rejection
    rej = client.post(
        f"/api/admin/users/{applicant_id}/reject",
        json={"reason": "Unverified domain affiliation"},
        headers=_csrf_headers(client),
    )
    assert rej.status_code == 200
    assert rej.json()["user"]["account_status"] == "REJECTED"
    assert rej.json()["user"]["rejection_reason"] == "Unverified domain affiliation"
    assert sent_emails[-1]["email_type"] == "ACCOUNT_REJECTED"

    audit = db_session.execute(
        select(ApprovalAuditLog).where(
            ApprovalAuditLog.user_id == applicant_id,
            ApprovalAuditLog.action == "REJECT",
        )
    ).scalar_one()
    assert audit.reason == "Unverified domain affiliation"
    assert audit.new_status == "REJECTED"

    client.cookies.clear()
    assert login_user(client, "reject.me@medibridge.example", password=VALID_PASSWORD).status_code == 403

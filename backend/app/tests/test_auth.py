from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import get_settings
from app.core.security import create_access_token, generate_opaque_token, hash_password, hash_token, verify_password
from app.models.password_reset import PasswordResetToken
from app.models.refresh_session import RefreshSession
from app.models.user import AccountStatus, User, UserRole

VALID_PASSWORD = "MedBridge!2026Secure"


def register_user(client, email="analyst@medibridge.example", password=VALID_PASSWORD, extra=None):
    payload = {
        "full_name": "Priya Nair",
        "email": email,
        "organisation": "MediBridge International Healthcare",
        "password": password,
    }
    if extra:
        payload.update(extra)
    return client.post("/api/auth/register", json=payload)


def create_approved_user(
    db_session,
    *,
    email="approved@medibridge.example",
    role=UserRole.ANALYST,
    is_primary_admin=False,
    password=VALID_PASSWORD,
) -> User:
    user = User(
        full_name="Approved User" if role != UserRole.ADMIN else "Primary Admin",
        email=email,
        organisation="MediBridge International Healthcare",
        password_hash=hash_password(password),
        role=role,
        account_status=AccountStatus.APPROVED,
        email_verified=True,
        email_verified_at=datetime.now(timezone.utc),
        is_primary_admin=is_primary_admin,
        approved_at=datetime.now(timezone.utc),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def login_user(client, email, password=VALID_PASSWORD, remember_me=False):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password, "remember_me": remember_me},
    )


def test_registration_creates_pending_approval_and_hashes_password(client, db_session, sent_emails):
    resp = register_user(client)
    assert resp.status_code == 201
    data = resp.json()
    assert data["verification_email_sent"] is True
    assert data["admin_notified"] is False
    assert data["user"]["role"] == "ANALYST"
    assert data["user"]["account_status"] == "PENDING_APPROVAL"
    assert data["user"]["email_verified"] is False
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]

    settings = get_settings()
    assert settings.ACCESS_COOKIE_NAME not in client.cookies
    assert settings.REFRESH_COOKIE_NAME not in client.cookies

    user = db_session.execute(select(User).where(User.email == "analyst@medibridge.example")).scalar_one()
    assert user.account_status == AccountStatus.PENDING_APPROVAL
    assert user.email_verified is False
    assert user.role == UserRole.ANALYST
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password(VALID_PASSWORD, user.password_hash)

    assert len(sent_emails) == 1
    assert sent_emails[0]["recipient"] == "analyst@medibridge.example"
    assert sent_emails[0]["email_type"] == "EMAIL_VERIFICATION_OTP"


def test_public_registration_cannot_create_admin_or_auto_approve(client, db_session):
    resp = register_user(
        client,
        email="escalate@medibridge.example",
        extra={"role": "ADMIN", "account_status": "APPROVED", "is_primary_admin": True},
    )
    assert resp.status_code == 201
    assert resp.json()["user"]["role"] == "ANALYST"
    assert resp.json()["user"]["account_status"] == "PENDING_APPROVAL"

    user = db_session.execute(select(User).where(User.email == "escalate@medibridge.example")).scalar_one()
    assert user.role == UserRole.ANALYST
    assert user.account_status == AccountStatus.PENDING_APPROVAL
    assert user.is_primary_admin is False


def test_duplicate_email_rejection(client):
    assert register_user(client, email="dup@medibridge.example").status_code == 201
    assert register_user(client, email="DUP@medibridge.example").status_code == 409


def test_pending_user_cannot_login_or_access_protected_apis(client, db_session):
    assert register_user(client, email="pending@medibridge.example").status_code == 201

    # Unverified user gets EMAIL_NOT_VERIFIED
    unverified_login = login_user(client, "pending@medibridge.example")
    assert unverified_login.status_code == 403
    assert unverified_login.json()["code"] == "EMAIL_NOT_VERIFIED"

    # Verified but pending approval user gets ACCOUNT_PENDING_APPROVAL
    user = db_session.execute(select(User).where(User.email == "pending@medibridge.example")).scalar_one()
    user.email_verified = True
    db_session.commit()

    login_resp = login_user(client, "pending@medibridge.example")
    assert login_resp.status_code == 403
    assert login_resp.json()["code"] == "ACCOUNT_PENDING_APPROVAL"
    assert "awaiting administrator approval" in login_resp.json()["detail"].lower()

    settings = get_settings()
    assert settings.ACCESS_COOKIE_NAME not in client.cookies
    assert settings.REFRESH_COOKIE_NAME not in client.cookies

    # Even with a forged/existing JWT for a pending user, backend rejects protected APIs
    jwt_token = create_access_token(user.id, user.role.value, settings)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {jwt_token}"}).status_code == 403
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {jwt_token}"}).status_code == 403


def test_approved_user_login_profile_and_refresh_rotation(client, db_session):
    create_approved_user(db_session, email="active@medibridge.example")

    login_resp = login_user(client, "active@medibridge.example", remember_me=True)
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["account_status"] == "APPROVED"

    settings = get_settings()
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)
    old_refresh = client.cookies.get(settings.REFRESH_COOKIE_NAME)

    assert client.get("/api/auth/me").status_code == 200
    assert client.get("/api/users/me").status_code == 200

    # Missing CSRF header fails
    assert client.post("/api/auth/refresh").status_code == 403

    # Valid CSRF header rotates refresh cookie
    refresh_resp = client.post("/api/auth/refresh", headers={settings.CSRF_HEADER_NAME: csrf})
    assert refresh_resp.status_code == 200
    assert client.cookies.get(settings.REFRESH_COOKIE_NAME) != old_refresh


def test_incorrect_password_and_unknown_email_return_generic_error(client, db_session):
    create_approved_user(db_session, email="valid@medibridge.example")

    wrong_pw = login_user(client, "valid@medibridge.example", password="WrongPassword!999")
    unknown = login_user(client, "missing@medibridge.example", password="WrongPassword!999")

    assert wrong_pw.status_code == 401
    assert unknown.status_code == 401
    assert wrong_pw.json()["detail"] == unknown.json()["detail"]


def test_rejected_and_suspended_users_cannot_login(client, db_session):
    rejected = create_approved_user(db_session, email="rejected@medibridge.example")
    rejected.account_status = AccountStatus.REJECTED
    suspended = create_approved_user(db_session, email="suspended@medibridge.example")
    suspended.account_status = AccountStatus.SUSPENDED
    db_session.commit()

    rej_resp = login_user(client, "rejected@medibridge.example")
    assert rej_resp.status_code == 403
    assert "not approved" in rej_resp.json()["detail"].lower()

    susp_resp = login_user(client, "suspended@medibridge.example")
    assert susp_resp.status_code == 403
    assert "suspended" in susp_resp.json()["detail"].lower()


def test_logout_revokes_session_and_rejects_expired_tokens(client, db_session):
    user = create_approved_user(db_session, email="logout@medibridge.example")
    assert login_user(client, "logout@medibridge.example").status_code == 200

    settings = get_settings()
    csrf = client.cookies.get(settings.CSRF_COOKIE_NAME)
    saved_refresh = client.cookies.get(settings.REFRESH_COOKIE_NAME)

    assert client.post("/api/auth/logout", headers={settings.CSRF_HEADER_NAME: csrf}).status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    client.cookies.set(settings.REFRESH_COOKIE_NAME, saved_refresh)
    client.cookies.set(settings.CSRF_COOKIE_NAME, csrf)
    assert client.post("/api/auth/refresh", headers={settings.CSRF_HEADER_NAME: csrf}).status_code == 401

    expired_jwt = create_access_token(user.id, user.role.value, settings, expires_delta=timedelta(minutes=-5))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_jwt}"}).status_code == 401

    raw_refresh = generate_opaque_token(32)
    db_session.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            remember_me=False,
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
    )
    db_session.commit()
    client.cookies.set(settings.REFRESH_COOKIE_NAME, raw_refresh)
    assert client.post("/api/auth/refresh", headers={settings.CSRF_HEADER_NAME: csrf}).status_code == 401


def test_password_reset_flow_and_token_reuse_rejection(client, db_session, sent_emails):
    user = create_approved_user(db_session, email="reset@medibridge.example")

    forgot_resp = client.post("/api/auth/forgot-password", json={"email": "reset@medibridge.example"})
    assert forgot_resp.status_code == 200
    assert any(m["email_type"] == "PASSWORD_RESET" for m in sent_emails)

    raw_token = generate_opaque_token(32)
    db_session.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
    )
    db_session.commit()

    new_password = "NewEnterprise!2026Password"
    assert client.post("/api/auth/reset-password", json={"token": raw_token, "new_password": new_password}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": raw_token, "new_password": "Another!2026Password"}).status_code == 400
    assert login_user(client, "reset@medibridge.example", password=VALID_PASSWORD).status_code == 401
    assert login_user(client, "reset@medibridge.example", password=new_password).status_code == 200


def test_login_rate_limiting(client, db_session):
    create_approved_user(db_session, email="ratelimit@medibridge.example")
    settings = get_settings()
    for _ in range(settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS):
        assert login_user(client, "ratelimit@medibridge.example", password="WrongPassword!123").status_code == 401
    assert login_user(client, "ratelimit@medibridge.example", password="WrongPassword!123").status_code == 429

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.dependencies import ensure_user_can_authenticate
from app.core.exceptions import AuthenticationError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.models.refresh_session import RefreshSession
from app.models.user import AccountStatus, User
from app.services.user_service import get_user_by_email


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Verify credentials and enforce PostgreSQL account_status before granting any session."""
    user = get_user_by_email(db, email)
    if user is None:
        verify_dummy_password(password)
        raise AuthenticationError("Invalid email or password.")

    if not verify_password(password, user.password_hash):
        raise AuthenticationError("Invalid email or password.")

    ensure_user_can_authenticate(user)

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    user.last_login_at = _utcnow()
    db.commit()
    db.refresh(user)
    return user


def issue_session_tokens(
    db: Session,
    user: User,
    *,
    remember_me: bool,
    settings: Settings,
) -> tuple[str, str, str]:
    """Issue a new access JWT, persisted refresh token, and CSRF token for verified APPROVED users only."""
    ensure_user_can_authenticate(user)

    raw_refresh = generate_opaque_token(48)
    csrf_token = generate_opaque_token(32)

    lifetime = (
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        if remember_me
        else timedelta(hours=settings.SESSION_REFRESH_EXPIRE_HOURS)
    )
    refresh_session = RefreshSession(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        remember_me=remember_me,
        expires_at=_utcnow() + lifetime,
    )
    db.add(refresh_session)
    db.commit()

    access_token = create_access_token(user.id, user.role.value, settings)
    return access_token, raw_refresh, csrf_token


def rotate_refresh_session(
    db: Session,
    raw_refresh_token: str | None,
    settings: Settings,
) -> tuple[User, str, str, str, bool]:
    """Validate and rotate an active refresh session, re-checking account_status on every refresh."""
    if not raw_refresh_token:
        raise AuthenticationError("Refresh session missing.")

    token_digest = hash_token(raw_refresh_token)
    stmt = select(RefreshSession).where(RefreshSession.token_hash == token_digest)
    session_row = db.execute(stmt).scalar_one_or_none()

    if session_row is None:
        raise AuthenticationError("Invalid refresh session.")

    if session_row.revoked_at is not None:
        revoke_all_user_sessions(db, session_row.user_id)
        raise AuthenticationError("Refresh session has been revoked.")

    now = _utcnow()
    if _ensure_aware(session_row.expires_at) <= now:
        session_row.revoked_at = now
        db.commit()
        raise AuthenticationError("Refresh session expired.")

    user = db.get(User, session_row.user_id)
    if user is None:
        raise AuthenticationError("Invalid refresh session.")
    if not user.email_verified or user.account_status != AccountStatus.APPROVED:
        session_row.revoked_at = now
        db.commit()
        ensure_user_can_authenticate(user)

    remember_me = session_row.remember_me
    session_row.revoked_at = now

    new_raw_refresh = generate_opaque_token(48)
    new_csrf = generate_opaque_token(32)
    lifetime = (
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        if remember_me
        else timedelta(hours=settings.SESSION_REFRESH_EXPIRE_HOURS)
    )
    db.add(
        RefreshSession(
            user_id=user.id,
            token_hash=hash_token(new_raw_refresh),
            remember_me=remember_me,
            expires_at=now + lifetime,
        )
    )
    db.commit()

    new_access = create_access_token(user.id, user.role.value, settings)
    return user, new_access, new_raw_refresh, new_csrf, remember_me


def revoke_refresh_session(db: Session, raw_refresh_token: str | None) -> None:
    if not raw_refresh_token:
        return
    token_digest = hash_token(raw_refresh_token)
    stmt = select(RefreshSession).where(
        RefreshSession.token_hash == token_digest,
        RefreshSession.revoked_at.is_(None),
    )
    session_row = db.execute(stmt).scalar_one_or_none()
    if session_row is not None:
        session_row.revoked_at = _utcnow()
        db.commit()


def revoke_all_user_sessions(db: Session, user_id) -> None:
    db.execute(
        update(RefreshSession)
        .where(RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=_utcnow())
    )
    db.commit()

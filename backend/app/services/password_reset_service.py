import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.exceptions import BadRequestError
from app.core.security import generate_opaque_token, hash_password, hash_token
from app.models.password_reset import PasswordResetToken
from app.models.user import AccountStatus, User
from app.services import auth_service, email_service
from app.services.user_service import get_user_by_email


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _write_dev_mailbox_entry(
    *,
    email: str,
    reset_url: str,
    expires_at: datetime,
    settings: Settings,
) -> None:
    """Write reset link to a local gitignored dev mailbox (never active in production, never logged)."""
    if not settings.is_development:
        return

    mailbox_dir = Path(settings.DEV_MAILBOX_DIR)
    mailbox_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "email": email,
        "reset_url": reset_url,
        "expires_at": expires_at.isoformat(),
        "created_at": _utcnow().isoformat(),
    }
    (mailbox_dir / "latest_reset.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def read_dev_mailbox_entry(settings: Settings) -> dict | None:
    if not settings.is_development:
        return None
    target = Path(settings.DEV_MAILBOX_DIR) / "latest_reset.json"
    if not target.exists():
        return None
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def request_password_reset(db: Session, email: str, settings: Settings) -> None:
    """Create a hashed single-use reset token if a verified APPROVED account exists. Never leaks existence."""
    user = get_user_by_email(db, email)
    if user is None or not user.email_verified or user.account_status != AccountStatus.APPROVED:
        return

    now = _utcnow()
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )

    raw_token = generate_opaque_token(32)
    expires_at = now + timedelta(minutes=settings.RESET_TOKEN_EXPIRE_MINUTES)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=expires_at,
        )
    )
    db.commit()

    origin = settings.allowed_origins[0] if settings.allowed_origins else "http://localhost:5173"
    reset_url = f"{origin}/reset-password?token={raw_token}"

    email_service.notify_password_reset(db, user, reset_url, settings)
    _write_dev_mailbox_entry(
        email=user.email,
        reset_url=reset_url,
        expires_at=expires_at,
        settings=settings,
    )


def _get_valid_reset_record(db: Session, raw_token: str) -> PasswordResetToken | None:
    token_digest = hash_token(raw_token.strip())
    stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == token_digest)
    record = db.execute(stmt).scalar_one_or_none()
    if record is None:
        return None
    if record.used_at is not None:
        return None
    if _ensure_aware(record.expires_at) <= _utcnow():
        return None
    return record


def validate_reset_token(db: Session, raw_token: str) -> bool:
    record = _get_valid_reset_record(db, raw_token)
    if record is None:
        return False
    user = db.get(User, record.user_id)
    return user is not None and user.email_verified and user.account_status == AccountStatus.APPROVED


def reset_password_with_token(db: Session, raw_token: str, new_password: str) -> None:
    """Verify single-use reset token, update password hash, and revoke active sessions."""
    record = _get_valid_reset_record(db, raw_token)
    if record is None:
        raise BadRequestError("Invalid or expired password reset link.")

    user = db.get(User, record.user_id)
    if user is None or not user.email_verified or user.account_status != AccountStatus.APPROVED:
        raise BadRequestError("Invalid or expired password reset link.")

    now = _utcnow()
    record.used_at = now
    user.password_hash = hash_password(new_password)
    db.commit()

    auth_service.revoke_all_user_sessions(db, user.id)

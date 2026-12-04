from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.exceptions import BadRequestError
from app.core.security import compute_otp_hmac, generate_numeric_otp, verify_otp_hmac
from app.models.audit_log import ApprovalAuditLog
from app.models.email_log import EmailDeliveryLog
from app.models.email_verification_code import EmailVerificationCode
from app.models.user import AccountStatus, User
from app.services import email_service


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _invalidate_active_codes(db: Session, user_id, now: datetime) -> None:
    db.execute(
        update(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user_id,
            EmailVerificationCode.is_used.is_(False),
            EmailVerificationCode.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )


def _latest_otp_email_failed(db: Session, user_id) -> bool:
    latest_log = db.execute(
        select(EmailDeliveryLog)
        .where(
            EmailDeliveryLog.related_user_id == user_id,
            EmailDeliveryLog.email_type == "EMAIL_VERIFICATION_OTP",
        )
        .order_by(desc(EmailDeliveryLog.created_at))
        .limit(1)
    ).scalar_one_or_none()
    return latest_log is not None and latest_log.delivery_status == "FAILED"


def issue_and_send_otp(db: Session, user: User, settings: Settings) -> bool:
    """Create a fresh six-digit HMAC-hashed OTP, invalidate prior codes, and send email."""
    now = _utcnow()
    _invalidate_active_codes(db, user.id, now)

    otp_code = generate_numeric_otp(6)
    otp_digest = compute_otp_hmac(user.id, otp_code, settings)
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    db.add(
        EmailVerificationCode(
            user_id=user.id,
            otp_digest=otp_digest,
            expires_at=expires_at,
            attempt_count=0,
            max_attempts=settings.OTP_MAX_ATTEMPTS,
            is_used=False,
            created_at=now,
        )
    )
    db.commit()

    email_log = email_service.send_verification_otp_email(db, user, otp_code, settings)
    return email_log.delivery_status == "SENT"


def resend_verification_otp(
    db: Session,
    *,
    email: str,
    settings: Settings,
) -> tuple[bool, str, int]:
    """Re-issue a six-digit verification OTP while enforcing cooldown and hourly rate limits."""
    normalized = email.strip().lower()
    user = db.execute(
        select(User).where(User.email == normalized).with_for_update()
    ).scalar_one_or_none()

    if user is None or user.email_verified or user.account_status != AccountStatus.PENDING_APPROVAL:
        return (
            True,
            "If your account requires email verification, a new verification code has been sent.",
            0,
        )

    now = _utcnow()
    latest_code = db.execute(
        select(EmailVerificationCode)
        .where(EmailVerificationCode.user_id == user.id)
        .order_by(desc(EmailVerificationCode.created_at))
        .limit(1)
    ).scalar_one_or_none()

    if latest_code is not None and not _latest_otp_email_failed(db, user.id):
        elapsed = (now - _ensure_aware(latest_code.created_at)).total_seconds()
        if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
            remaining = max(1, int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {remaining} seconds before requesting a new verification code.",
                headers={"Retry-After": str(remaining)},
            )

    hour_cutoff = now - timedelta(hours=1)
    recent_count = db.execute(
        select(func.count(EmailVerificationCode.id)).where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.created_at >= hour_cutoff,
        )
    ).scalar_one()

    # Initial signup issues 1 code; allow up to OTP_RESEND_MAX_PER_HOUR (3) additional resends per hour
    if recent_count >= settings.OTP_RESEND_MAX_PER_HOUR + 1:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP resend requests reached for this hour. Please try again later.",
            headers={"Retry-After": "3600"},
        )

    sent = issue_and_send_otp(db, user, settings)
    if not sent:
        return (
            False,
            "Verification email delivery failed. Please check your mail configuration or try again.",
            0,
        )
    return (
        True,
        "A new six-digit verification code has been sent to your email address.",
        settings.OTP_RESEND_COOLDOWN_SECONDS,
    )


def verify_email_otp(
    db: Session,
    *,
    email: str,
    otp_code: str,
    settings: Settings,
) -> tuple[User, bool]:
    """Verify six-digit OTP transactionally, mark email_verified=True, and notify Admin."""
    normalized = email.strip().lower()
    user = db.execute(
        select(User).where(User.email == normalized).with_for_update()
    ).scalar_one_or_none()

    if user is None:
        raise BadRequestError("Invalid or expired verification code.", code="OTP_INVALID")

    if user.email_verified:
        raise BadRequestError("This email address is already verified.", code="EMAIL_ALREADY_VERIFIED")

    code_row = db.execute(
        select(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.is_used.is_(False),
            EmailVerificationCode.invalidated_at.is_(None),
        )
        .order_by(desc(EmailVerificationCode.created_at))
        .limit(1)
        .with_for_update()
    ).scalar_one_or_none()

    if code_row is None:
        raise BadRequestError("Invalid or expired verification code.", code="OTP_INVALID")

    now = _utcnow()
    if _ensure_aware(code_row.expires_at) <= now:
        code_row.invalidated_at = now
        db.commit()
        raise BadRequestError(
            "Verification code has expired. Please request a new code.",
            code="OTP_EXPIRED",
        )

    if code_row.attempt_count >= code_row.max_attempts:
        code_row.invalidated_at = now
        db.commit()
        raise BadRequestError(
            "Too many incorrect attempts. This code is no longer valid — please request a new code.",
            code="OTP_MAX_ATTEMPTS",
        )

    if not verify_otp_hmac(user.id, otp_code.strip(), code_row.otp_digest, settings):
        code_row.attempt_count += 1
        if code_row.attempt_count >= code_row.max_attempts:
            code_row.invalidated_at = now
            db.commit()
            raise BadRequestError(
                "Too many incorrect attempts. This code has been invalidated — please request a new code.",
                code="OTP_MAX_ATTEMPTS",
            )
        remaining = code_row.max_attempts - code_row.attempt_count
        db.commit()
        raise BadRequestError(
            f"Incorrect verification code. {remaining} attempt{'s' if remaining != 1 else ''} remaining.",
            code="OTP_INVALID",
        )

    code_row.is_used = True
    code_row.verified_at = now
    user.email_verified = True
    user.email_verified_at = now

    db.add(
        ApprovalAuditLog(
            user_id=user.id,
            action="EMAIL_VERIFIED",
            performed_by=None,
            previous_status=user.account_status.value,
            new_status=user.account_status.value,
            reason="Applicant verified work email via six-digit OTP",
        )
    )
    db.commit()
    db.refresh(user)

    admin_email_log = email_service.notify_admin_new_registration(db, user, settings)
    return user, admin_email_log.delivery_status == "SENT"


def get_verification_status(db: Session, *, email: str, settings: Settings) -> dict:
    """Return safe verification and resend cooldown status without leaking account existence."""
    normalized = email.strip().lower()
    user = db.execute(select(User).where(User.email == normalized)).scalar_one_or_none()
    if user is None:
        return {
            "email_verified": False,
            "can_resend": True,
            "cooldown_seconds": 0,
            "expires_in_seconds": 0,
        }

    if user.email_verified:
        return {
            "email_verified": True,
            "can_resend": False,
            "cooldown_seconds": 0,
            "expires_in_seconds": 0,
        }

    now = _utcnow()
    latest_code = db.execute(
        select(EmailVerificationCode)
        .where(EmailVerificationCode.user_id == user.id)
        .order_by(desc(EmailVerificationCode.created_at))
        .limit(1)
    ).scalar_one_or_none()

    cooldown = 0
    expires_in = 0
    if latest_code is not None:
        if not _latest_otp_email_failed(db, user.id):
            elapsed = (now - _ensure_aware(latest_code.created_at)).total_seconds()
            if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
                cooldown = max(1, int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed))
        if not latest_code.is_used and latest_code.invalidated_at is None:
            rem_exp = (_ensure_aware(latest_code.expires_at) - now).total_seconds()
            expires_in = max(0, int(rem_exp))

    return {
        "email_verified": False,
        "can_resend": cooldown == 0,
        "cooldown_seconds": cooldown,
        "expires_in_seconds": expires_in,
    }

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.dependencies import get_current_user, verify_csrf_if_cookie_auth, verify_origin
from app.core.exceptions import EmailDeliveryError
from app.core.rate_limit import rate_limiter
from app.core.security import clear_auth_cookies, set_auth_cookies
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthSessionResponse,
    EmailVerificationStatusResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    RegisterResponse,
    ResendOtpRequest,
    ResendOtpResponse,
    ResetPasswordRequest,
    ResetTokenValidateRequest,
    ResetTokenValidateResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.schemas.user import UserResponse
from app.services import auth_service, email_otp_service, email_service, password_reset_service, user_service

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_origin)],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RegisterResponse:
    rate_limiter.check(
        f"register:{_client_ip(request)}",
        settings.REGISTER_RATE_LIMIT_MAX_ATTEMPTS,
        settings.REGISTER_RATE_LIMIT_WINDOW_SECONDS,
    )
    user = user_service.create_user(db, payload)
    verification_sent = email_otp_service.issue_and_send_otp(db, user, settings)

    if not verification_sent:
        raise EmailDeliveryError(
            "Registration was saved as pending verification, but the verification email could not be delivered. Please retry sending the OTP.",
            code="OTP_EMAIL_DELIVERY_FAILED",
            extra={"email": user.email, "verification_email_sent": False},
        )

    return RegisterResponse(
        user=UserResponse.model_validate(user),
        verification_email_sent=True,
        admin_notified=False,
        message=(
            "Registration created. We sent a six-digit verification code to your email address. "
            "Verify your email to submit your request for administrator approval."
        ),
    )


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    dependencies=[Depends(verify_origin)],
)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> VerifyEmailResponse:
    ip = _client_ip(request)
    rate_limiter.check(
        f"verify-otp:ip:{ip}",
        settings.OTP_VERIFY_RATE_LIMIT_MAX_ATTEMPTS,
        settings.OTP_VERIFY_RATE_LIMIT_WINDOW_SECONDS,
    )
    rate_limiter.check(
        f"verify-otp:acct:{ip}:{payload.email}",
        settings.OTP_VERIFY_RATE_LIMIT_MAX_ATTEMPTS,
        settings.OTP_VERIFY_RATE_LIMIT_WINDOW_SECONDS,
    )

    user, admin_notified = email_otp_service.verify_email_otp(
        db,
        email=payload.email,
        otp_code=payload.otp,
        settings=settings,
    )
    if admin_notified:
        message = (
            "Email verified successfully. Your registration request has been sent to the "
            "administrator for approval."
        )
    else:
        message = (
            "Email verified successfully. Your account is now in the pending approval queue, "
            "though the automatic administrator notification email failed to deliver."
        )

    return VerifyEmailResponse(
        user=UserResponse.model_validate(user),
        admin_notified=admin_notified,
        message=message,
    )


@router.post(
    "/resend-otp",
    response_model=ResendOtpResponse,
    dependencies=[Depends(verify_origin)],
)
def resend_otp(
    payload: ResendOtpRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ResendOtpResponse:
    rate_limiter.check(
        f"resend-otp:ip:{_client_ip(request)}",
        settings.OTP_VERIFY_RATE_LIMIT_MAX_ATTEMPTS,
        settings.OTP_VERIFY_RATE_LIMIT_WINDOW_SECONDS,
    )
    email_sent, message, cooldown = email_otp_service.resend_verification_otp(
        db,
        email=payload.email,
        settings=settings,
    )
    if not email_sent:
        raise EmailDeliveryError(
            message,
            code="OTP_EMAIL_DELIVERY_FAILED",
            extra={"email": payload.email, "email_sent": False, "cooldown_seconds": cooldown},
        )
    return ResendOtpResponse(
        email_sent=True,
        cooldown_seconds=cooldown,
        message=message,
    )


@router.get("/email-verification-status", response_model=EmailVerificationStatusResponse)
def email_verification_status(
    email: EmailStr = Query(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EmailVerificationStatusResponse:
    status_info = email_otp_service.get_verification_status(
        db,
        email=str(email),
        settings=settings,
    )
    return EmailVerificationStatusResponse(**status_info)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[Depends(verify_origin)],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    ip = _client_ip(request)
    rate_limiter.check(
        f"login:ip:{ip}",
        settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
        settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    )
    rate_limiter.check(
        f"login:acct:{ip}:{payload.email}",
        settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
        settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    )

    user = auth_service.authenticate_user(db, payload.email, payload.password)
    access_token, refresh_token, csrf_token = auth_service.issue_session_tokens(
        db,
        user,
        remember_me=payload.remember_me,
        settings=settings,
    )
    set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
        remember_me=payload.remember_me,
        settings=settings,
    )
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        message="Signed in successfully.",
    )


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    dependencies=[Depends(verify_origin), Depends(verify_csrf_if_cookie_auth)],
)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    user, new_access, new_refresh, new_csrf, remember_me = auth_service.rotate_refresh_session(
        db,
        raw_refresh,
        settings,
    )
    set_auth_cookies(
        response,
        access_token=new_access,
        refresh_token=new_refresh,
        csrf_token=new_csrf,
        remember_me=remember_me,
        settings=settings,
    )
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        message="Session refreshed.",
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    dependencies=[Depends(verify_origin), Depends(verify_csrf_if_cookie_auth)],
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    auth_service.revoke_refresh_session(db, raw_refresh)
    clear_auth_cookies(response, settings)
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(verify_origin)],
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    ip = _client_ip(request)
    rate_limiter.check(
        f"forgot:{ip}",
        settings.FORGOT_PASSWORD_RATE_LIMIT_MAX_ATTEMPTS,
        settings.FORGOT_PASSWORD_RATE_LIMIT_WINDOW_SECONDS,
    )
    password_reset_service.request_password_reset(db, payload.email, settings)
    return MessageResponse(
        message="If an approved account with that email exists, a password reset link has been sent."
    )


@router.post(
    "/reset-password/validate",
    response_model=ResetTokenValidateResponse,
    dependencies=[Depends(verify_origin)],
)
def validate_reset_token(
    payload: ResetTokenValidateRequest,
    db: Session = Depends(get_db),
) -> ResetTokenValidateResponse:
    is_valid = password_reset_service.validate_reset_token(db, payload.token)
    if not is_valid:
        return ResetTokenValidateResponse(
            valid=False,
            message="This password reset link is invalid or has expired.",
        )
    return ResetTokenValidateResponse(valid=True, message="Reset token is valid.")


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(verify_origin)],
)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    password_reset_service.reset_password_with_token(db, payload.token, payload.new_password)
    return MessageResponse(message="Your password has been reset. Please sign in.")


class DevTestEmailRequest(BaseModel):
    recipient: EmailStr | None = None


@router.get("/dev/reset-preview", include_in_schema=False)
def dev_reset_preview(settings: Settings = Depends(get_settings)) -> dict:
    """Development-only mailbox inspection endpoint; disabled outside APP_ENV=development."""
    if not settings.is_development:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found.")
    entry = password_reset_service.read_dev_mailbox_entry(settings)
    if entry is None:
        return {"available": False, "message": "No recent development reset link found."}
    return {"available": True, **entry}


@router.get("/dev/email-health", include_in_schema=False)
def dev_email_health(settings: Settings = Depends(get_settings)) -> dict:
    """Development-only provider & SMTP connectivity check (sends no OTP or email)."""
    if not settings.is_development:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found.")
    return email_service.check_email_provider_health(settings)


@router.post("/dev/email-test", include_in_schema=False)
def dev_email_test(
    payload: DevTestEmailRequest | None = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Development-only controlled live email test endpoint (disabled outside APP_ENV=development)."""
    if not settings.is_development:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found.")
    target = str(payload.recipient).strip().lower() if payload and payload.recipient else (settings.ADMIN_EMAIL or "")
    if not target:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide a recipient email or configure ADMIN_EMAIL.",
        )
    log = email_service.send_diagnostic_test_email(db, recipient=target, settings=settings)
    if log.delivery_status != "SENT":
        raise EmailDeliveryError(
            f"Test email delivery failed: {log.error_message}",
            code="EMAIL_DELIVERY_FAILED",
            extra={"delivery_log_id": str(log.id), "recipient": target},
        )
    return {
        "delivery_status": log.delivery_status,
        "recipient": log.recipient,
        "provider": settings.EMAIL_PROVIDER,
        "provider_message_id": log.provider_message_id,
        "delivery_log_id": str(log.id),
    }

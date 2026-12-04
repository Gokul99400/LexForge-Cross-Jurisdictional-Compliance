from urllib.parse import urlparse
from uuid import UUID

import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.exceptions import AccountStatusError, AuthenticationError, PermissionDeniedError
from app.core.security import constant_time_equals, decode_access_token
from app.database.session import get_db
from app.models.user import AccountStatus, User


STATUS_DENIAL_MESSAGES: dict[AccountStatus, tuple[str, str]] = {
    AccountStatus.PENDING_APPROVAL: (
        "ACCOUNT_PENDING_APPROVAL",
        "Your account is awaiting administrator approval. Please wait for approval notification.",
    ),
    AccountStatus.REJECTED: (
        "ACCOUNT_REJECTED",
        "Your registration request was not approved. Please contact your organisation administrator.",
    ),
    AccountStatus.SUSPENDED: (
        "ACCOUNT_SUSPENDED",
        "Your account is currently suspended. Contact your administrator.",
    ),
}


def ensure_user_can_authenticate(user: User) -> None:
    """Enforce both email verification and APPROVED account status independently."""
    if not user.email_verified:
        raise AccountStatusError(
            "Please verify your email address before signing in.",
            code="EMAIL_NOT_VERIFIED",
        )
    if user.account_status != AccountStatus.APPROVED:
        code, message = STATUS_DENIAL_MESSAGES.get(
            user.account_status,
            ("ACCOUNT_ACCESS_RESTRICTED", "Account access is restricted."),
        )
        raise AccountStatusError(message, code=code)


def _extract_origin(header_value: str) -> str:
    parsed = urlparse(header_value.strip())
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def verify_origin(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Validate Origin / Referer on state-changing requests against configured FRONTEND_ORIGIN."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    allowed = {o.lower() for o in settings.allowed_origins}
    origin = request.headers.get("origin")
    if origin:
        if _extract_origin(origin) not in allowed:
            raise PermissionDeniedError("Cross-origin request rejected.")
        return

    referer = request.headers.get("referer")
    if referer:
        if _extract_origin(referer) not in allowed:
            raise PermissionDeniedError("Invalid request referer.")


def verify_csrf_if_cookie_auth(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Require matching double-submit CSRF cookie + header when cookie auth is used on unsafe methods."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return

    has_auth_cookie = bool(
        request.cookies.get(settings.ACCESS_COOKIE_NAME)
        or request.cookies.get(settings.REFRESH_COOKIE_NAME)
    )
    if not has_auth_cookie:
        return

    cookie_csrf = request.cookies.get(settings.CSRF_COOKIE_NAME)
    header_csrf = request.headers.get(settings.CSRF_HEADER_NAME)
    if not constant_time_equals(cookie_csrf, header_csrf):
        raise PermissionDeniedError("CSRF validation failed.")


def _extract_access_token(request: Request, settings: Settings) -> str | None:
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        if token:
            return token
    return request.cookies.get(settings.ACCESS_COOKIE_NAME)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Resolve and validate the authenticated APPROVED user from JWT access cookie or Bearer header."""
    token = _extract_access_token(request, settings)
    if not token:
        raise AuthenticationError("Authentication required.")

    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, ValueError):
        raise AuthenticationError("Invalid or expired session.")

    user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError("Invalid or expired session.")
    ensure_user_can_authenticate(user)
    return user

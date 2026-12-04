from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formatdate, parseaddr
from html import escape
import json
import logging
from pathlib import Path
import smtplib
from uuid import UUID, uuid4

import httpx
from sqlalchemy.orm import Session

from app.config import Settings
from app.models.email_log import EmailDeliveryLog
from app.models.user import User

logger = logging.getLogger("lexforge.email")

_PLACEHOLDER_EMAILS = {
    "your-admin-email@example.com",
    "another-email-you-control@gmail.com",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _frontend_base_url(settings: Settings) -> str:
    return settings.allowed_origins[0] if settings.allowed_origins else "http://localhost:5173"


def build_email_otp_verification_email(user: User, otp_code: str) -> tuple[str, str, str]:
    subject = "LexForge — Verify Your Email Address"
    text_body = (
        "Welcome to LexForge.\n\n"
        "Use the verification code below to confirm your email address.\n\n"
        f"{otp_code}\n\n"
        "This code expires in 5 minutes.\n\n"
        "If you did not request a LexForge account, ignore this email.\n"
        "Do not share your verification code.\n"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;color:#172033;max-width:600px;margin:0 auto;padding:24px;border:1px solid #E2E8F0;border-radius:8px;">
      <p style="font-size:12px;font-weight:700;letter-spacing:0.08em;color:#2563EB;margin:0 0 8px;">LEXFORGE SECURITY</p>
      <h2 style="margin:0 0 12px;font-size:20px;">Welcome to LexForge.</h2>
      <p style="margin:0 0 16px;font-size:14px;color:#475569;">Use the verification code below to confirm your email address.</p>
      <div style="background:#F7F9FC;border:1px solid #CBD5E1;border-radius:8px;padding:18px;text-align:center;margin:0 0 18px;">
        <span style="font-family:monospace;font-size:32px;font-weight:700;letter-spacing:0.35em;color:#101B2D;">{escape(otp_code)}</span>
      </div>
      <p style="margin:0 0 12px;font-size:13px;font-weight:600;color:#172033;">This code expires in 5 minutes.</p>
      <p style="margin:0;font-size:12px;color:#64748B;">If you did not request a LexForge account, ignore this email. Do not share your verification code.</p>
    </div>
    """
    return subject, text_body, html_body


def build_admin_approval_request_email(applicant: User, settings: Settings) -> tuple[str, str, str]:
    approvals_url = f"{_frontend_base_url(settings)}/admin/approvals"
    reg_date = applicant.created_at.strftime("%Y-%m-%d %H:%M UTC")
    verification_label = "Verified" if applicant.email_verified else "Unverified"
    subject = "New Verified LexForge Account Approval Request"

    text_body = (
        "A new user with a verified email address has requested access to LexForge.\n\n"
        f"Applicant name: {applicant.full_name}\n"
        f"Applicant email: {applicant.email}\n"
        f"Organisation: {applicant.organisation}\n"
        f"Registration date: {reg_date}\n"
        f"Email verification status: {verification_label}\n\n"
        f"Review and approve or reject this request inside LexForge:\n{approvals_url}\n\n"
        "Note: Opening the link does not approve the account automatically. "
        "Administrator authentication and explicit review are required."
    )

    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;color:#172033;max-width:600px;margin:0 auto;padding:24px;border:1px solid #E2E8F0;border-radius:8px;">
      <p style="font-size:12px;font-weight:700;letter-spacing:0.08em;color:#2563EB;margin:0 0 8px;">LEXFORGE SECURITY</p>
      <h2 style="margin:0 0 12px;font-size:20px;">New Verified LexForge Account Approval Request</h2>
      <p style="margin:0 0 16px;color:#475569;font-size:14px;">A new user has verified their email address and is awaiting administrator approval.</p>
      <table style="width:100%;border-collapse:collapse;font-size:14px;margin-bottom:20px;">
        <tr><td style="padding:6px 0;color:#64748B;width:175px;">Applicant name</td><td style="padding:6px 0;font-weight:600;">{escape(applicant.full_name)}</td></tr>
        <tr><td style="padding:6px 0;color:#64748B;">Applicant email</td><td style="padding:6px 0;">{escape(applicant.email)}</td></tr>
        <tr><td style="padding:6px 0;color:#64748B;">Organisation</td><td style="padding:6px 0;">{escape(applicant.organisation)}</td></tr>
        <tr><td style="padding:6px 0;color:#64748B;">Registration date</td><td style="padding:6px 0;">{escape(reg_date)}</td></tr>
        <tr><td style="padding:6px 0;color:#64748B;">Email verification status</td><td style="padding:6px 0;font-weight:600;color:#16A34A;">{escape(verification_label)}</td></tr>
      </table>
      <a href="{escape(approvals_url)}" style="display:inline-block;background:#2563EB;color:#FFFFFF;text-decoration:none;padding:10px 18px;border-radius:6px;font-size:14px;font-weight:600;">Open Admin Approvals</a>
      <p style="margin:18px 0 0;font-size:12px;color:#64748B;">Opening this link does not approve the account automatically. You must sign in as Administrator inside LexForge to approve or reject.</p>
    </div>
    """
    return subject, text_body, html_body


def build_account_approved_email(user: User, settings: Settings) -> tuple[str, str, str]:
    login_url = f"{_frontend_base_url(settings)}/login"
    subject = "Your LexForge Account Has Been Approved"
    text_body = (
        f"Hello {user.full_name},\n\n"
        "Your LexForge registration request has been approved by an administrator.\n"
        f"Assigned role: {user.role.value}\n"
        f"Organisation: {user.organisation}\n\n"
        f"Sign in to your workspace: {login_url}\n"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;color:#172033;max-width:600px;margin:0 auto;padding:24px;border:1px solid #E2E8F0;border-radius:8px;">
      <p style="font-size:12px;font-weight:700;letter-spacing:0.08em;color:#0D9488;margin:0 0 8px;">LEXFORGE</p>
      <h2 style="margin:0 0 12px;font-size:20px;">Your account has been approved</h2>
      <p style="margin:0 0 16px;font-size:14px;color:#475569;">Hello {escape(user.full_name)}, your LexForge access request for <strong>{escape(user.organisation)}</strong> has been approved.</p>
      <p style="margin:0 0 20px;font-size:14px;">Assigned role: <strong>{escape(user.role.value)}</strong></p>
      <a href="{escape(login_url)}" style="display:inline-block;background:#2563EB;color:#FFFFFF;text-decoration:none;padding:10px 18px;border-radius:6px;font-size:14px;font-weight:600;">Sign in to LexForge</a>
    </div>
    """
    return subject, text_body, html_body


def build_account_rejected_email(user: User, reason: str) -> tuple[str, str, str]:
    subject = "Update on Your LexForge Registration Request"
    text_body = (
        f"Hello {user.full_name},\n\n"
        "Your LexForge registration request was not approved.\n"
        f"Reason provided: {reason}\n\n"
        "If you believe this is an error, please contact your organisation administrator.\n"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;color:#172033;max-width:600px;margin:0 auto;padding:24px;border:1px solid #E2E8F0;border-radius:8px;">
      <p style="font-size:12px;font-weight:700;letter-spacing:0.08em;color:#2563EB;margin:0 0 8px;">LEXFORGE</p>
      <h2 style="margin:0 0 12px;font-size:20px;">Registration request update</h2>
      <p style="margin:0 0 12px;font-size:14px;color:#475569;">Hello {escape(user.full_name)}, your registration request for {escape(user.organisation)} was not approved.</p>
      <div style="background:#FEF2F2;border:1px solid #FECACA;border-radius:6px;padding:12px;font-size:13px;color:#991B1B;margin-bottom:16px;">
        <strong>Reason:</strong> {escape(reason)}
      </div>
      <p style="margin:0;font-size:13px;color:#64748B;">Please contact your organisation administrator if you require assistance.</p>
    </div>
    """
    return subject, text_body, html_body


def build_password_reset_email(user: User, reset_url: str) -> tuple[str, str, str]:
    subject = "Reset Your LexForge Password"
    text_body = (
        f"Hello {user.full_name},\n\n"
        "We received a request to reset your LexForge password.\n"
        f"Open the link below to set a new password:\n{reset_url}\n\n"
        "If you did not request this change, you can safely ignore this message.\n"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;color:#172033;max-width:600px;margin:0 auto;padding:24px;border:1px solid #E2E8F0;border-radius:8px;">
      <p style="font-size:12px;font-weight:700;letter-spacing:0.08em;color:#2563EB;margin:0 0 8px;">LEXFORGE SECURITY</p>
      <h2 style="margin:0 0 12px;font-size:20px;">Reset your password</h2>
      <p style="margin:0 0 18px;font-size:14px;color:#475569;">Click the button below to choose a new password for your LexForge account.</p>
      <a href="{escape(reset_url)}" style="display:inline-block;background:#2563EB;color:#FFFFFF;text-decoration:none;padding:10px 18px;border-radius:6px;font-size:14px;font-weight:600;">Reset Password</a>
      <p style="margin:18px 0 0;font-size:12px;color:#64748B;">If you did not request this reset, you may ignore this email.</p>
    </div>
    """
    return subject, text_body, html_body


def _resolve_sender_address(settings: Settings) -> str:
    """Resolve a routable From header; replace unroutable .local senders when SMTP_USERNAME is set."""
    configured = (settings.EMAIL_FROM or "").strip()
    display_name, addr = parseaddr(configured)
    provider = settings.EMAIL_PROVIDER.lower()
    if provider in ("smtp", "mailpit") and settings.SMTP_USERNAME:
        if not addr or addr.lower().endswith(".local"):
            logger.warning("EMAIL_FROM uses a non-routable SMTP sender; using the configured SMTP identity.")
            label = display_name or "LexForge Security"
            return f"{label} <{settings.SMTP_USERNAME}>"
    return configured or "LexForge Security <no-reply@lexforge.local>"


def _send_via_smtp(
    *,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str,
    settings: Settings,
) -> str:
    from_header = _resolve_sender_address(settings)
    _, from_addr = parseaddr(from_header)

    msg = EmailMessage()
    msg["From"] = from_header
    msg["To"] = recipient
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg_id = f"<{uuid4()}@{from_addr.split('@')[-1] if '@' in from_addr else 'lexforge.local'}>"
    msg["Message-ID"] = msg_id
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    smtp_cls = smtplib.SMTP_SSL if settings.SMTP_PORT == 465 else smtplib.SMTP
    try:
        with smtp_cls(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as client:
            client.ehlo()
            if settings.SMTP_USE_TLS and settings.SMTP_PORT != 465:
                client.starttls()
                client.ehlo()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                client.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            refused = client.send_message(msg)
            if refused:
                raise smtplib.SMTPRecipientsRefused(refused)
    except smtplib.SMTPAuthenticationError as exc:
        logger.error(
            "SMTP authentication failed; port=%s code=%s",
            settings.SMTP_PORT,
            exc.smtp_code,
        )
        raise
    except (smtplib.SMTPException, OSError) as exc:
        logger.error(
            "SMTP transport error; port=%s tls=%s error_type=%s",
            settings.SMTP_PORT,
            settings.SMTP_USE_TLS,
            type(exc).__name__,
        )
        raise
    return msg_id


def _send_via_resend(
    *,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str,
    settings: Settings,
) -> str:
    if not settings.RESEND_API_KEY:
        raise RuntimeError("RESEND_API_KEY is not configured.")
    resp = httpx.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "from": settings.EMAIL_FROM,
            "to": [recipient],
            "subject": subject,
            "text": text_body,
            "html": html_body,
        },
        timeout=10.0,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Resend API error ({resp.status_code}): {resp.text}")
    data = resp.json()
    return str(data.get("id") or uuid4())


def _send_via_dev_mailbox(
    *,
    recipient: str,
    email_type: str,
    subject: str,
    text_body: str,
    settings: Settings,
) -> str:
    if settings.is_production:
        raise RuntimeError("dev_mailbox provider cannot be used in production.")
    mailbox_dir = Path(settings.DEV_MAILBOX_DIR)
    mailbox_dir.mkdir(parents=True, exist_ok=True)
    msg_id = f"dev-{uuid4()}"
    entry = {
        "id": msg_id,
        "recipient": recipient,
        "email_type": email_type,
        "subject": subject,
        "body": text_body,
        "created_at": _utcnow().isoformat(),
    }
    outbox_file = mailbox_dir / "outbox.jsonl"
    with outbox_file.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    return msg_id


def _dispatch_message(
    *,
    recipient: str,
    email_type: str,
    subject: str,
    text_body: str,
    html_body: str,
    settings: Settings,
) -> str:
    provider = settings.EMAIL_PROVIDER.lower()
    if provider in ("smtp", "mailpit"):
        return _send_via_smtp(
            recipient=recipient,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            settings=settings,
        )
    if provider == "resend":
        return _send_via_resend(
            recipient=recipient,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            settings=settings,
        )
    if provider == "dev_mailbox":
        return _send_via_dev_mailbox(
            recipient=recipient,
            email_type=email_type,
            subject=subject,
            text_body=text_body,
            settings=settings,
        )
    raise RuntimeError(f"Unsupported email provider: {settings.EMAIL_PROVIDER}")


def send_and_log_email(
    db: Session,
    *,
    recipient: str,
    email_type: str,
    subject: str,
    text_body: str,
    html_body: str,
    settings: Settings,
    related_user_id: UUID | None = None,
) -> EmailDeliveryLog:
    """Attempt email delivery and always persist delivery outcome in email_delivery_logs."""
    logger.info(
        "Dispatching email type=%s provider=%s",
        email_type,
        settings.EMAIL_PROVIDER,
    )
    try:
        provider_id = _dispatch_message(
            recipient=recipient,
            email_type=email_type,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            settings=settings,
        )
        logger.info(
            "Email delivered type=%s provider=%s",
            email_type,
            settings.EMAIL_PROVIDER,
        )
        log = EmailDeliveryLog(
            recipient=recipient,
            email_type=email_type,
            delivery_status="SENT",
            provider_message_id=provider_id,
            error_message=None,
            related_user_id=related_user_id,
        )
    except Exception as exc:
        logger.error(
            "Email delivery failed; type=%s provider=%s error_type=%s",
            email_type,
            settings.EMAIL_PROVIDER,
            type(exc).__name__,
        )
        log = EmailDeliveryLog(
            recipient=recipient,
            email_type=email_type,
            delivery_status="FAILED",
            provider_message_id=None,
            error_message=str(exc)[:1000],
            related_user_id=related_user_id,
        )

    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def check_email_provider_health(settings: Settings) -> dict:
    """Verify email provider config and live SMTP connectivity without sending any OTP or email."""
    provider = settings.EMAIL_PROVIDER.lower()
    resolved_from = _resolve_sender_address(settings)
    warnings: list[str] = []

    if not settings.ADMIN_EMAIL:
        warnings.append("ADMIN_EMAIL is not configured.")
    elif settings.ADMIN_EMAIL.strip().lower() in _PLACEHOLDER_EMAILS:
        warnings.append(f"ADMIN_EMAIL is set to placeholder '{settings.ADMIN_EMAIL}'. Replace it with your real admin mailbox.")

    if settings.EMAIL_FROM.lower().endswith(".local>") or settings.EMAIL_FROM.lower().endswith(".local"):
        if settings.SMTP_USERNAME:
            warnings.append(
                f"EMAIL_FROM uses a .local address; runtime sender is automatically normalized to {resolved_from}."
            )
        else:
            warnings.append("EMAIL_FROM uses a .local domain which public mail providers may reject.")

    result = {
        "ok": False,
        "provider": provider,
        "smtp_host": settings.SMTP_HOST if provider in ("smtp", "mailpit") else None,
        "smtp_port": settings.SMTP_PORT if provider in ("smtp", "mailpit") else None,
        "smtp_use_tls": settings.SMTP_USE_TLS if provider in ("smtp", "mailpit") else None,
        "smtp_auth_configured": bool(settings.SMTP_USERNAME and settings.SMTP_PASSWORD),
        "from_address": resolved_from,
        "admin_email_configured": bool(settings.ADMIN_EMAIL),
        "warnings": warnings,
        "connectivity": "unknown",
        "error": None,
    }

    if provider in ("smtp", "mailpit"):
        smtp_cls = smtplib.SMTP_SSL if settings.SMTP_PORT == 465 else smtplib.SMTP
        try:
            with smtp_cls(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as client:
                client.ehlo()
                if settings.SMTP_USE_TLS and settings.SMTP_PORT != 465:
                    client.starttls()
                    client.ehlo()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    client.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                client.noop()
            result["ok"] = True
            result["connectivity"] = "ok"
        except Exception as exc:
            logger.error(
                "Email health check failed; provider=%s port=%s error_type=%s",
                provider,
                settings.SMTP_PORT,
                type(exc).__name__,
            )
            result["connectivity"] = "failed"
            result["error"] = f"{type(exc).__name__}: {exc}"
    elif provider == "resend":
        if settings.RESEND_API_KEY:
            result["ok"] = True
            result["connectivity"] = "configured"
        else:
            result["connectivity"] = "failed"
            result["error"] = "RESEND_API_KEY is missing."
    elif provider == "dev_mailbox":
        if settings.is_production:
            result["connectivity"] = "failed"
            result["error"] = "dev_mailbox is disabled in production."
        else:
            result["ok"] = True
            result["connectivity"] = "local_file_outbox"
            warnings.append("EMAIL_PROVIDER is 'dev_mailbox'; emails are written locally, not sent to real inboxes.")
    else:
        result["connectivity"] = "failed"
        result["error"] = f"Unsupported EMAIL_PROVIDER: {settings.EMAIL_PROVIDER}"

    return result


def send_diagnostic_test_email(
    db: Session,
    *,
    recipient: str,
    settings: Settings,
) -> EmailDeliveryLog:
    """Send a controlled non-OTP diagnostic test email through the live provider."""
    subject = "LexForge — Live Email Delivery Test"
    now_iso = _utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    text_body = (
        "This is a controlled LexForge email delivery test.\n\n"
        f"Provider: {settings.EMAIL_PROVIDER}\n"
        f"Timestamp: {now_iso}\n"
        "No OTP or authentication credential is included in this message.\n"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;color:#172033;max-width:600px;margin:0 auto;padding:24px;border:1px solid #E2E8F0;border-radius:8px;">
      <p style="font-size:12px;font-weight:700;letter-spacing:0.08em;color:#0D9488;margin:0 0 8px;">LEXFORGE DIAGNOSTIC</p>
      <h2 style="margin:0 0 12px;font-size:20px;">Live Email Delivery Test</h2>
      <p style="margin:0 0 12px;font-size:14px;color:#475569;">Your LexForge backend successfully delivered this test email via <strong>{escape(settings.EMAIL_PROVIDER)}</strong>.</p>
      <p style="margin:0;font-size:12px;color:#64748B;">Sent at {escape(now_iso)} · No OTP or secret included.</p>
    </div>
    """
    return send_and_log_email(
        db,
        recipient=recipient,
        email_type="DIAGNOSTIC_TEST",
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        settings=settings,
    )


def send_verification_otp_email(
    db: Session,
    user: User,
    otp_code: str,
    settings: Settings,
) -> EmailDeliveryLog:
    subject, text_body, html_body = build_email_otp_verification_email(user, otp_code)
    return send_and_log_email(
        db,
        recipient=user.email,
        email_type="EMAIL_VERIFICATION_OTP",
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        settings=settings,
        related_user_id=user.id,
    )


def notify_admin_new_registration(
    db: Session,
    applicant: User,
    settings: Settings,
) -> EmailDeliveryLog:
    """Send registration approval alert to configured ADMIN_EMAIL. Never fails registration on mail error."""
    if not settings.ADMIN_EMAIL:
        log = EmailDeliveryLog(
            recipient="UNCONFIGURED",
            email_type="ADMIN_APPROVAL_REQUEST",
            delivery_status="FAILED",
            error_message="ADMIN_EMAIL environment variable is not configured.",
            related_user_id=applicant.id,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    subject, text_body, html_body = build_admin_approval_request_email(applicant, settings)
    return send_and_log_email(
        db,
        recipient=settings.ADMIN_EMAIL,
        email_type="ADMIN_APPROVAL_REQUEST",
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        settings=settings,
        related_user_id=applicant.id,
    )


def notify_user_approved(db: Session, user: User, settings: Settings) -> EmailDeliveryLog:
    subject, text_body, html_body = build_account_approved_email(user, settings)
    return send_and_log_email(
        db,
        recipient=user.email,
        email_type="ACCOUNT_APPROVED",
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        settings=settings,
        related_user_id=user.id,
    )


def notify_user_rejected(db: Session, user: User, reason: str, settings: Settings) -> EmailDeliveryLog:
    subject, text_body, html_body = build_account_rejected_email(user, reason)
    return send_and_log_email(
        db,
        recipient=user.email,
        email_type="ACCOUNT_REJECTED",
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        settings=settings,
        related_user_id=user.id,
    )


def notify_password_reset(db: Session, user: User, reset_url: str, settings: Settings) -> EmailDeliveryLog:
    subject, text_body, html_body = build_password_reset_email(user, reset_url)
    return send_and_log_email(
        db,
        recipient=user.email,
        email_type="PASSWORD_RESET",
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        settings=settings,
        related_user_id=user.id,
    )


def retry_failed_email(
    db: Session,
    log: EmailDeliveryLog,
    settings: Settings,
) -> EmailDeliveryLog:
    """Retry a failed email delivery record using the associated user and email_type."""
    target_user = db.get(User, log.related_user_id) if log.related_user_id else None
    if target_user is None:
        log.retry_count += 1
        log.error_message = "Associated user record no longer exists."
        db.commit()
        db.refresh(log)
        return log

    if log.email_type == "ADMIN_APPROVAL_REQUEST":
        if not settings.ADMIN_EMAIL:
            log.retry_count += 1
            log.error_message = "ADMIN_EMAIL environment variable is not configured."
            db.commit()
            db.refresh(log)
            return log
        recipient = settings.ADMIN_EMAIL
        subject, text_body, html_body = build_admin_approval_request_email(target_user, settings)
    elif log.email_type == "ACCOUNT_APPROVED":
        recipient = target_user.email
        subject, text_body, html_body = build_account_approved_email(target_user, settings)
    elif log.email_type == "ACCOUNT_REJECTED":
        recipient = target_user.email
        subject, text_body, html_body = build_account_rejected_email(
            target_user,
            target_user.rejection_reason or "Registration declined by administrator.",
        )
    else:
        log.retry_count += 1
        log.error_message = f"Email type '{log.email_type}' cannot be automatically retried."
        db.commit()
        db.refresh(log)
        return log

    log.retry_count += 1
    log.recipient = recipient
    try:
        provider_id = _dispatch_message(
            recipient=recipient,
            email_type=log.email_type,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            settings=settings,
        )
        log.delivery_status = "SENT"
        log.provider_message_id = provider_id
        log.error_message = None
    except Exception as exc:
        log.delivery_status = "FAILED"
        log.error_message = str(exc)[:1000]

    db.commit()
    db.refresh(log)
    return log

import argparse
import getpass
import logging
import re
import sys
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.core.security import hash_password, validate_password_strength
from app.database.session import SessionLocal
from app.models.audit_log import ApprovalAuditLog
from app.models.user import AccountStatus, User, UserRole
from app.services import email_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("lexforge.cli")

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_admin_command() -> int:
    settings = get_settings()
    admin_email = (settings.ADMIN_EMAIL or "").strip().lower()

    if not admin_email or admin_email == "your-admin-email@example.com" or not _EMAIL_RE.match(admin_email):
        print(
            "ERROR: ADMIN_EMAIL is missing or still set to a placeholder.\n"
            "Configure ADMIN_EMAIL in backend/.env (for example: ADMIN_EMAIL=your-mailbox@domain.com) "
            "and re-run: python -m app.cli create-admin",
            file=sys.stderr,
        )
        return 1

    with SessionLocal() as db:
        existing_admin = db.execute(
            select(User).where((User.role == UserRole.ADMIN) | (User.email == admin_email))
        ).scalar_one_or_none()

        if existing_admin is not None:
            print(
                f"ERROR: Initial Admin bootstrap is blocked — an account already exists "
                f"({existing_admin.email}, role={existing_admin.role.value}).",
                file=sys.stderr,
            )
            return 1

        print(f"Bootstrapping primary LexForge Administrator for: {admin_email}")
        full_name = input("Full name [LexForge Administrator]: ").strip() or "LexForge Administrator"
        organisation = (
            input("Organisation [MediBridge International Healthcare]: ").strip()
            or "MediBridge International Healthcare"
        )

        password = getpass.getpass("Admin password (hidden): ")
        confirm = getpass.getpass("Confirm Admin password (hidden): ")

        if password != confirm:
            print("ERROR: Passwords do not match.", file=sys.stderr)
            return 1

        try:
            validate_password_strength(password)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

        now = datetime.now(timezone.utc)
        admin_user = User(
            full_name=full_name,
            email=admin_email,
            organisation=organisation,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            account_status=AccountStatus.APPROVED,
            email_verified=True,
            email_verified_at=now,
            is_primary_admin=True,
            approved_at=now,
        )
        db.add(admin_user)
        db.flush()

        db.add(
            ApprovalAuditLog(
                user_id=admin_user.id,
                action="BOOTSTRAP_ADMIN",
                performed_by=admin_user.id,
                previous_status=None,
                new_status=AccountStatus.APPROVED.value,
                reason="Initial primary administrator created via CLI bootstrap",
            )
        )
        db.commit()

        logger.info("Primary Admin bootstrap completed for email=%s user_id=%s", admin_email, admin_user.id)
        print(f"SUCCESS: Primary Admin account created and APPROVED for {admin_email}.")
        return 0


def promote_admin_command(email: str | None, *, confirmed: bool) -> int:
    if not confirmed:
        print(
            "ERROR: Promotion requires the explicit --confirm option and an interactive email confirmation.",
            file=sys.stderr,
        )
        return 1
    target_email = (email or "").strip().lower()
    if not _EMAIL_RE.match(target_email):
        print("ERROR: Provide a valid existing account email with --email.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        target = db.execute(
            select(User).where(User.email == target_email).with_for_update()
        ).scalar_one_or_none()
        if target is None:
            print("ERROR: No existing account matches that email.", file=sys.stderr)
            return 1
        if target.account_status != AccountStatus.APPROVED or not target.email_verified:
            print(
                "ERROR: Only an already-approved, email-verified account can be promoted. "
                "Resolve its account status through the normal approval workflow first.",
                file=sys.stderr,
            )
            return 1
        if target.is_primary_admin:
            print("ERROR: This account is already the primary Admin.", file=sys.stderr)
            return 1

        primary_admin = db.execute(
            select(User).where(User.is_primary_admin.is_(True)).with_for_update()
        ).scalar_one_or_none()
        if primary_admin is not None:
            print(
                "ERROR: Promotion blocked because a primary Admin already exists "
                f"({primary_admin.email}).",
                file=sys.stderr,
            )
            return 1

        confirmation = input(f"Type {target_email} to promote this existing account to primary Admin: ").strip().lower()
        if confirmation != target_email:
            print("ERROR: Confirmation did not match; no account changes were made.", file=sys.stderr)
            return 1

        previous_role = target.role
        target.role = UserRole.ADMIN
        target.is_primary_admin = True
        db.add(
            ApprovalAuditLog(
                user_id=target.id,
                action="CLI_PROMOTE_PRIMARY_ADMIN",
                performed_by=target.id,
                previous_status=previous_role.value,
                new_status=UserRole.ADMIN.value,
                reason=(
                    "Explicit CLI recovery promotion. Existing account, password hash, "
                    "email verification, and approval status were preserved."
                ),
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            print(
                "ERROR: A primary Admin was created concurrently; no promotion was committed.",
                file=sys.stderr,
            )
            return 1

        logger.info("Existing account promoted to primary Admin: email=%s user_id=%s", target_email, target.id)
        print(f"SUCCESS: Existing approved account promoted to primary Admin: {target_email}.")
        return 0


def check_email_command() -> int:
    settings = get_settings()
    health = email_service.check_email_provider_health(settings)
    print(f"EMAIL_PROVIDER: {health['provider']}")
    print(f"FROM_ADDRESS:   {health['from_address']}")
    print(f"CONNECTIVITY:   {health['connectivity']}")
    if health["smtp_host"]:
        print(f"SMTP_TARGET:    {health['smtp_host']}:{health['smtp_port']} (tls={health['smtp_use_tls']})")
    for w in health["warnings"]:
        print(f"WARNING:        {w}")
    if not health["ok"]:
        print(f"ERROR:          {health['error']}", file=sys.stderr)
        return 1
    print("SUCCESS: Email provider configuration and connectivity verified.")
    return 0


def send_test_email_command(recipient: str | None) -> int:
    settings = get_settings()
    target = (recipient or settings.ADMIN_EMAIL or "").strip().lower()
    if not _EMAIL_RE.match(target):
        print("ERROR: Provide a valid recipient email via --to or configure ADMIN_EMAIL.", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        log = email_service.send_diagnostic_test_email(db, recipient=target, settings=settings)
    if log.delivery_status != "SENT":
        print(f"ERROR: Delivery failed ({log.error_message})", file=sys.stderr)
        return 1
    print(f"SUCCESS: Test email accepted by {settings.EMAIL_PROVIDER} for {target} (message_id={log.provider_message_id}).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="LexForge administrative CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("create-admin", help="Bootstrap the first LexForge Administrator account")
    promote_parser = subparsers.add_parser(
        "promote-admin",
        help="Promote one existing approved, verified account when no primary Admin exists",
    )
    promote_parser.add_argument("--email", required=True, help="Email of the existing account to promote")
    promote_parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm that this explicit recovery operation is intended",
    )
    subparsers.add_parser("check-email", help="Verify email provider config and live SMTP connectivity")
    test_email_parser = subparsers.add_parser("send-test-email", help="Send a controlled diagnostic test email")
    test_email_parser.add_argument("--to", required=False, help="Recipient email address (defaults to ADMIN_EMAIL)")

    args = parser.parse_args(argv)
    if args.command == "create-admin":
        return create_admin_command()
    if args.command == "promote-admin":
        return promote_admin_command(args.email, confirmed=args.confirm)
    if args.command == "check-email":
        return check_email_command()
    if args.command == "send-test-email":
        return send_test_email_command(args.to)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.core.security import hash_password
from app.models.audit_log import ApprovalAuditLog
from app.models.user import AccountStatus, User, UserRole
from app.schemas.auth import RegisterRequest


def get_user_by_email(db: Session, email: str) -> User | None:
    normalized = email.strip().lower()
    stmt = select(User).where(User.email == normalized)
    return db.execute(stmt).scalar_one_or_none()


def get_user_by_id(db: Session, user_id: UUID) -> User | None:
    return db.get(User, user_id)


def create_user(db: Session, payload: RegisterRequest) -> User:
    """Create a public user account with strict ANALYST role and PENDING_APPROVAL status."""
    existing = get_user_by_email(db, payload.email)
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    user = User(
        full_name=payload.full_name,
        email=payload.email.strip().lower(),
        organisation=payload.organisation,
        password_hash=hash_password(payload.password),
        role=UserRole.ANALYST,
        account_status=AccountStatus.PENDING_APPROVAL,
        email_verified=False,
        is_primary_admin=False,
    )
    db.add(user)
    try:
        db.flush()
        db.add(
            ApprovalAuditLog(
                user_id=user.id,
                action="REGISTER",
                performed_by=None,
                previous_status=None,
                new_status=AccountStatus.PENDING_APPROVAL.value,
                reason="Public user registration submitted",
            )
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("An account with this email already exists.")
    db.refresh(user)
    return user

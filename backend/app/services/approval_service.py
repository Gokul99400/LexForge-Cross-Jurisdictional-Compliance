from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.core.exceptions import BadRequestError, NotFoundError, PermissionDeniedError
from app.models.audit_log import ApprovalAuditLog
from app.models.email_log import EmailDeliveryLog
from app.models.user import AccountStatus, User, UserRole
from app.schemas.admin import (
    AdminUserDetailResponse,
    AuditLogResponse,
    EmailDeliveryLogResponse,
    PaginatedUsersResponse,
    UserSummaryCounts,
)
from app.schemas.user import UserResponse
from app.services import auth_service, email_service


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_user_summary_counts(db: Session) -> UserSummaryCounts:
    total = db.execute(select(func.count(User.id))).scalar_one()
    verified_pending = db.execute(
        select(func.count(User.id)).where(
            User.account_status == AccountStatus.PENDING_APPROVAL,
            User.email_verified.is_(True),
        )
    ).scalar_one()
    rows = db.execute(
        select(User.account_status, func.count(User.id)).group_by(User.account_status)
    ).all()
    counts = {status: count for status, count in rows}
    return UserSummaryCounts(
        total_users=total,
        pending_requests=verified_pending,
        approved_accounts=counts.get(AccountStatus.APPROVED, 0),
        rejected_accounts=counts.get(AccountStatus.REJECTED, 0),
        suspended_accounts=counts.get(AccountStatus.SUSPENDED, 0),
    )


def list_pending_users(db: Session) -> list[User]:
    stmt = (
        select(User)
        .where(
            User.account_status == AccountStatus.PENDING_APPROVAL,
            User.email_verified.is_(True),
        )
        .order_by(User.created_at.asc())
    )
    return list(db.execute(stmt).scalars().all())


def list_users(
    db: Session,
    *,
    q: str | None = None,
    status_filter: AccountStatus | None = None,
    role_filter: UserRole | None = None,
    email_verified_filter: bool | None = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedUsersResponse:
    stmt = select(User)

    if q and q.strip():
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.organisation.ilike(term),
            )
        )
    if status_filter is not None:
        stmt = stmt.where(User.account_status == status_filter)
    if role_filter is not None:
        stmt = stmt.where(User.role == role_filter)
    if email_verified_filter is not None:
        stmt = stmt.where(User.email_verified.is_(email_verified_filter))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    sort_columns = {
        "created_at": User.created_at,
        "full_name": User.full_name,
        "email": User.email,
        "organisation": User.organisation,
        "account_status": User.account_status,
        "role": User.role,
    }
    col = sort_columns.get(sort_by, User.created_at)
    order_fn = asc if sort_dir.lower() == "asc" else desc

    offset = (page - 1) * page_size
    items = db.execute(stmt.order_by(order_fn(col)).offset(offset).limit(page_size)).scalars().all()

    return PaginatedUsersResponse(
        items=[UserResponse.model_validate(u) for u in items],
        total=total,
        page=page,
        page_size=page_size,
        summary=get_user_summary_counts(db),
    )


def _format_audit_logs(db: Session, logs: list[ApprovalAuditLog]) -> list[AuditLogResponse]:
    user_ids = {l.user_id for l in logs} | {l.performed_by for l in logs if l.performed_by}
    users_by_id: dict[UUID, User] = {}
    if user_ids:
        rows = db.execute(select(User).where(User.id.in_(user_ids))).scalars().all()
        users_by_id = {u.id: u for u in rows}

    results: list[AuditLogResponse] = []
    for log in logs:
        target = users_by_id.get(log.user_id)
        actor = users_by_id.get(log.performed_by) if log.performed_by else None
        results.append(
            AuditLogResponse(
                id=log.id,
                user_id=log.user_id,
                user_email=target.email if target else None,
                user_name=target.full_name if target else None,
                action=log.action,
                performed_by=log.performed_by,
                actor_email=actor.email if actor else None,
                previous_status=log.previous_status,
                new_status=log.new_status,
                reason=log.reason,
                created_at=log.created_at,
            )
        )
    return results


def get_user_detail(db: Session, user_id: UUID) -> AdminUserDetailResponse:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")

    audit_rows = (
        db.execute(
            select(ApprovalAuditLog)
            .where(ApprovalAuditLog.user_id == user_id)
            .order_by(ApprovalAuditLog.created_at.desc())
            .limit(50)
        )
        .scalars()
        .all()
    )
    email_rows = (
        db.execute(
            select(EmailDeliveryLog)
            .where(EmailDeliveryLog.related_user_id == user_id)
            .order_by(EmailDeliveryLog.created_at.desc())
            .limit(50)
        )
        .scalars()
        .all()
    )

    return AdminUserDetailResponse(
        user=UserResponse.model_validate(user),
        audit_logs=_format_audit_logs(db, list(audit_rows)),
        email_logs=[EmailDeliveryLogResponse.model_validate(e) for e in email_rows],
    )


def approve_user(
    db: Session,
    *,
    target_user_id: UUID,
    admin_user: User,
    settings: Settings,
    reason: str | None = None,
) -> tuple[User, bool]:
    user = db.get(User, target_user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if not user.email_verified:
        raise BadRequestError(
            "Cannot approve an account whose email address has not been verified.",
            code="EMAIL_NOT_VERIFIED",
        )
    if user.account_status == AccountStatus.APPROVED:
        raise BadRequestError("User account is already approved.")
    if user.account_status == AccountStatus.SUSPENDED:
        raise BadRequestError("Suspended accounts must be reactivated rather than approved.")

    prev_status = user.account_status.value
    now = _utcnow()
    user.account_status = AccountStatus.APPROVED
    user.approved_by = admin_user.id
    user.approved_at = now
    user.rejection_reason = None

    db.add(
        ApprovalAuditLog(
            user_id=user.id,
            action="APPROVE",
            performed_by=admin_user.id,
            previous_status=prev_status,
            new_status=AccountStatus.APPROVED.value,
            reason=reason or "Approved by administrator",
        )
    )
    db.commit()
    db.refresh(user)

    email_log = email_service.notify_user_approved(db, user, settings)
    return user, email_log.delivery_status == "SENT"


def reject_user(
    db: Session,
    *,
    target_user_id: UUID,
    admin_user: User,
    reason: str,
    settings: Settings,
) -> tuple[User, bool]:
    user = db.get(User, target_user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if user.is_primary_admin:
        raise PermissionDeniedError("The primary administrator account cannot be rejected.")
    if user.id == admin_user.id:
        raise PermissionDeniedError("Administrators cannot reject their own account.")
    if user.account_status == AccountStatus.REJECTED:
        raise BadRequestError("User account is already rejected.")

    prev_status = user.account_status.value
    now = _utcnow()
    user.account_status = AccountStatus.REJECTED
    user.rejected_by = admin_user.id
    user.rejected_at = now
    user.rejection_reason = reason

    db.add(
        ApprovalAuditLog(
            user_id=user.id,
            action="REJECT",
            performed_by=admin_user.id,
            previous_status=prev_status,
            new_status=AccountStatus.REJECTED.value,
            reason=reason,
        )
    )
    db.commit()
    auth_service.revoke_all_user_sessions(db, user.id)
    db.refresh(user)

    email_log = email_service.notify_user_rejected(db, user, reason, settings)
    return user, email_log.delivery_status == "SENT"


def suspend_user(
    db: Session,
    *,
    target_user_id: UUID,
    admin_user: User,
    reason: str | None = None,
) -> User:
    user = db.get(User, target_user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if user.is_primary_admin:
        raise PermissionDeniedError("The primary administrator account cannot be suspended.")
    if user.id == admin_user.id:
        raise PermissionDeniedError("Administrators cannot suspend their own account.")
    if user.account_status == AccountStatus.SUSPENDED:
        raise BadRequestError("User account is already suspended.")

    prev_status = user.account_status.value
    user.account_status = AccountStatus.SUSPENDED

    db.add(
        ApprovalAuditLog(
            user_id=user.id,
            action="SUSPEND",
            performed_by=admin_user.id,
            previous_status=prev_status,
            new_status=AccountStatus.SUSPENDED.value,
            reason=reason or "Suspended by administrator",
        )
    )
    db.commit()
    auth_service.revoke_all_user_sessions(db, user.id)
    db.refresh(user)
    return user


def reactivate_user(
    db: Session,
    *,
    target_user_id: UUID,
    admin_user: User,
    settings: Settings,
    reason: str | None = None,
) -> tuple[User, bool]:
    user = db.get(User, target_user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if not user.email_verified:
        raise BadRequestError(
            "Cannot reactivate an account whose email address has not been verified.",
            code="EMAIL_NOT_VERIFIED",
        )
    if user.account_status == AccountStatus.APPROVED:
        raise BadRequestError("User account is already active.")

    prev_status = user.account_status.value
    now = _utcnow()
    user.account_status = AccountStatus.APPROVED
    user.approved_by = admin_user.id
    user.approved_at = now
    user.rejection_reason = None

    db.add(
        ApprovalAuditLog(
            user_id=user.id,
            action="REACTIVATE",
            performed_by=admin_user.id,
            previous_status=prev_status,
            new_status=AccountStatus.APPROVED.value,
            reason=reason or "Reactivated by administrator",
        )
    )
    db.commit()
    db.refresh(user)

    email_log = email_service.notify_user_approved(db, user, settings)
    return user, email_log.delivery_status == "SENT"


def update_user_role(
    db: Session,
    *,
    target_user_id: UUID,
    admin_user: User,
    new_role: UserRole,
) -> User:
    user = db.get(User, target_user_id)
    if user is None:
        raise NotFoundError("User not found.")
    if user.is_primary_admin and new_role != UserRole.ADMIN:
        raise PermissionDeniedError("The primary administrator cannot be demoted.")
    if user.id == admin_user.id and new_role != user.role:
        raise PermissionDeniedError("Administrators cannot modify their own role.")

    prev_role = user.role.value
    if prev_role == new_role.value:
        return user

    user.role = new_role
    db.add(
        ApprovalAuditLog(
            user_id=user.id,
            action="ROLE_CHANGE",
            performed_by=admin_user.id,
            previous_status=user.account_status.value,
            new_status=user.account_status.value,
            reason=f"Role updated from {prev_role} to {new_role.value}",
        )
    )
    db.commit()
    db.refresh(user)
    return user


def list_audit_logs(db: Session, limit: int = 100) -> list[AuditLogResponse]:
    logs = (
        db.execute(
            select(ApprovalAuditLog).order_by(ApprovalAuditLog.created_at.desc()).limit(limit)
        )
        .scalars()
        .all()
    )
    return _format_audit_logs(db, list(logs))


def list_email_logs(db: Session, limit: int = 100) -> list[EmailDeliveryLogResponse]:
    rows = (
        db.execute(
            select(EmailDeliveryLog).order_by(EmailDeliveryLog.created_at.desc()).limit(limit)
        )
        .scalars()
        .all()
    )
    return [EmailDeliveryLogResponse.model_validate(r) for r in rows]

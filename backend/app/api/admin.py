from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.dependencies import verify_csrf_if_cookie_auth, verify_origin
from app.core.exceptions import NotFoundError
from app.core.permissions import require_roles
from app.database.session import get_db
from app.models.email_log import EmailDeliveryLog
from app.models.user import AccountStatus, User, UserRole
from app.schemas.admin import (
    AdminActionResponse,
    AdminUserDetailResponse,
    ApprovalActionRequest,
    AuditLogResponse,
    EmailDeliveryLogResponse,
    PaginatedUsersResponse,
    RejectUserRequest,
    RoleUpdateRequest,
    SuspendUserRequest,
    UserSummaryCounts,
)
from app.schemas.user import UserResponse
from app.services import approval_service, email_service

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin Approvals & Users"],
    dependencies=[
        Depends(require_roles(UserRole.ADMIN)),
        Depends(verify_origin),
        Depends(verify_csrf_if_cookie_auth),
    ],
)


@router.get("/approvals/pending", response_model=PaginatedUsersResponse)
def get_pending_approvals(
    q: str | None = Query(default=None, max_length=120),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedUsersResponse:
    return approval_service.list_users(
        db,
        q=q,
        status_filter=AccountStatus.PENDING_APPROVAL,
        email_verified_filter=True,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/users/summary", response_model=UserSummaryCounts)
def get_users_summary(db: Session = Depends(get_db)) -> UserSummaryCounts:
    return approval_service.get_user_summary_counts(db)


@router.get("/users", response_model=PaginatedUsersResponse)
def list_users(
    q: str | None = Query(default=None, max_length=120),
    status: AccountStatus | None = Query(default=None),
    role: UserRole | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedUsersResponse:
    return approval_service.list_users(
        db,
        q=q,
        status_filter=status,
        role_filter=role,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/users/{user_id}", response_model=AdminUserDetailResponse)
def get_user_detail(
    user_id: UUID,
    db: Session = Depends(get_db),
) -> AdminUserDetailResponse:
    return approval_service.get_user_detail(db, user_id)


@router.post("/users/{user_id}/approve", response_model=AdminActionResponse)
def approve_user(
    user_id: UUID,
    payload: ApprovalActionRequest | None = None,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminActionResponse:
    user, email_notified = approval_service.approve_user(
        db,
        target_user_id=user_id,
        admin_user=admin_user,
        settings=settings,
        reason=payload.reason if payload else None,
    )
    msg = (
        f"Approved {user.email} and sent notification email."
        if email_notified
        else f"Approved {user.email}. Notification email delivery failed (logged for retry)."
    )
    return AdminActionResponse(
        user=UserResponse.model_validate(user),
        email_notified=email_notified,
        message=msg,
    )


@router.post("/users/{user_id}/reject", response_model=AdminActionResponse)
def reject_user(
    user_id: UUID,
    payload: RejectUserRequest,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminActionResponse:
    user, email_notified = approval_service.reject_user(
        db,
        target_user_id=user_id,
        admin_user=admin_user,
        reason=payload.reason,
        settings=settings,
    )
    msg = (
        f"Rejected {user.email} and sent notification email."
        if email_notified
        else f"Rejected {user.email}. Notification email delivery failed (logged for retry)."
    )
    return AdminActionResponse(
        user=UserResponse.model_validate(user),
        email_notified=email_notified,
        message=msg,
    )


@router.post("/users/{user_id}/suspend", response_model=AdminActionResponse)
def suspend_user(
    user_id: UUID,
    payload: SuspendUserRequest | None = None,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminActionResponse:
    user = approval_service.suspend_user(
        db,
        target_user_id=user_id,
        admin_user=admin_user,
        reason=payload.reason if payload else None,
    )
    return AdminActionResponse(
        user=UserResponse.model_validate(user),
        email_notified=False,
        message=f"Suspended {user.email} and revoked all active sessions.",
    )


@router.post("/users/{user_id}/reactivate", response_model=AdminActionResponse)
def reactivate_user(
    user_id: UUID,
    payload: ApprovalActionRequest | None = None,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminActionResponse:
    user, email_notified = approval_service.reactivate_user(
        db,
        target_user_id=user_id,
        admin_user=admin_user,
        settings=settings,
        reason=payload.reason if payload else None,
    )
    msg = (
        f"Reactivated {user.email} and sent notification email."
        if email_notified
        else f"Reactivated {user.email}. Notification email delivery failed (logged for retry)."
    )
    return AdminActionResponse(
        user=UserResponse.model_validate(user),
        email_notified=email_notified,
        message=msg,
    )


@router.patch("/users/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: UUID,
    payload: RoleUpdateRequest,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = approval_service.update_user_role(
        db,
        target_user_id=user_id,
        admin_user=admin_user,
        new_role=payload.role,
    )
    return UserResponse.model_validate(user)


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[AuditLogResponse]:
    return approval_service.list_audit_logs(db, limit=limit)


@router.get("/email-logs", response_model=list[EmailDeliveryLogResponse])
def get_email_logs(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[EmailDeliveryLogResponse]:
    return approval_service.list_email_logs(db, limit=limit)


@router.post("/email-logs/{log_id}/retry", response_model=EmailDeliveryLogResponse)
def retry_email_log(
    log_id: UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EmailDeliveryLogResponse:
    log = db.get(EmailDeliveryLog, log_id)
    if log is None:
        raise NotFoundError("Email delivery log not found.")
    updated = email_service.retry_failed_email(db, log, settings)
    return EmailDeliveryLogResponse.model_validate(updated)

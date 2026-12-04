import enum
from collections.abc import Callable

from fastapi import Depends

from app.core.dependencies import get_current_user
from app.core.exceptions import PermissionDeniedError
from app.models.user import User, UserRole


class Permission(str, enum.Enum):
    MANAGE_USERS = "manage_users"
    REVIEW_REGISTRATIONS = "review_registrations"
    APPROVE_REJECT_ACCOUNTS = "approve_reject_accounts"
    SUSPEND_REACTIVATE_ACCOUNTS = "suspend_reactivate_accounts"
    MANAGE_LEGAL_CORPUS = "manage_legal_corpus"
    CREATE_FEATURE_ANALYSIS = "create_feature_analysis"
    RUN_LEGAL_RESEARCH = "run_legal_research"
    USE_LEGAL_ASSISTANT = "use_legal_assistant"
    VIEW_CONFLICT_MATRIX = "view_conflict_matrix"
    VIEW_ARCHITECTURE = "view_architecture"
    DRAFT_POLICIES = "draft_policies"
    GENERATE_REPORTS = "generate_reports"
    REVIEW_LEGAL_EVIDENCE = "review_legal_evidence"
    REVIEW_INTERPRETATIONS = "review_interpretations"
    APPROVE_FINDINGS = "approve_findings"
    REVIEW_POLICIES = "review_policies"


ROLE_PERMISSIONS: dict[UserRole, set[Permission]] = {
    UserRole.ADMIN: set(Permission),
    UserRole.ANALYST: {
        Permission.CREATE_FEATURE_ANALYSIS,
        Permission.RUN_LEGAL_RESEARCH,
        Permission.USE_LEGAL_ASSISTANT,
        Permission.VIEW_CONFLICT_MATRIX,
        Permission.VIEW_ARCHITECTURE,
        Permission.DRAFT_POLICIES,
        Permission.GENERATE_REPORTS,
    },
    UserRole.LEGAL_REVIEWER: {
        Permission.MANAGE_LEGAL_CORPUS,
        Permission.REVIEW_LEGAL_EVIDENCE,
        Permission.USE_LEGAL_ASSISTANT,
        Permission.REVIEW_INTERPRETATIONS,
        Permission.APPROVE_FINDINGS,
        Permission.REVIEW_POLICIES,
        Permission.VIEW_CONFLICT_MATRIX,
        Permission.GENERATE_REPORTS,
    },
}


def has_permission(role: UserRole, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Enforce backend role membership independently of frontend navigation."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise PermissionDeniedError("Insufficient role permissions.")
        return current_user

    return _checker


def require_permission(permission: Permission) -> Callable[[User], User]:
    """Enforce backend granular permission check."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if not has_permission(current_user.role, permission):
            raise PermissionDeniedError("Insufficient permissions for this operation.")
        return current_user

    return _checker

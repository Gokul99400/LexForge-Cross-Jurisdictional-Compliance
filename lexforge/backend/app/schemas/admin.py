from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.user import UserRole
from app.schemas.user import UserResponse


class UserSummaryCounts(BaseModel):
    total_users: int
    pending_requests: int
    approved_accounts: int
    rejected_accounts: int
    suspended_accounts: int


class PaginatedUsersResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int
    summary: UserSummaryCounts


class ApprovalActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class RejectUserRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 3:
            raise ValueError("A rejection reason of at least 3 characters is required.")
        return cleaned


class SuspendUserRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class RoleUpdateRequest(BaseModel):
    role: UserRole


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    user_email: str | None = None
    user_name: str | None = None
    action: str
    performed_by: UUID | None = None
    actor_email: str | None = None
    previous_status: str | None = None
    new_status: str
    reason: str | None = None
    created_at: datetime


class EmailDeliveryLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    recipient: str
    email_type: str
    delivery_status: str
    provider_message_id: str | None = None
    error_message: str | None = None
    related_user_id: UUID | None = None
    retry_count: int
    created_at: datetime


class AdminUserDetailResponse(BaseModel):
    user: UserResponse
    audit_logs: list[AuditLogResponse]
    email_logs: list[EmailDeliveryLogResponse]


class AdminActionResponse(BaseModel):
    user: UserResponse
    email_notified: bool
    message: str

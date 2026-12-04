from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.user import AccountStatus, UserRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    organisation: str
    role: UserRole
    account_status: AccountStatus
    email_verified: bool
    email_verified_at: datetime | None = None
    is_primary_admin: bool
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None = None
    rejected_at: datetime | None = None
    rejection_reason: str | None = None
    last_login_at: datetime | None = None

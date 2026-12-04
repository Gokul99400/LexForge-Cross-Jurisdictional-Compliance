import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import validate_password_strength
from app.schemas.user import UserResponse

_SIX_DIGIT_OTP_RE = re.compile(r"^\d{6}$")


def _clean_text(value: str) -> str:
    return " ".join(value.strip().split())


class RegisterRequest(BaseModel):
    """Public registration payload. Role and account_status are strictly server-controlled."""

    model_config = ConfigDict(extra="ignore")

    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    organisation: str = Field(..., min_length=2, max_length=200)
    password: str = Field(..., min_length=10, max_length=128)

    @field_validator("full_name", "organisation")
    @classmethod
    def sanitize_text_fields(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if len(cleaned) < 2:
            raise ValueError("Must contain at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class RegisterResponse(BaseModel):
    user: UserResponse
    verification_email_sent: bool
    admin_notified: bool = False
    message: str


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("otp")
    @classmethod
    def validate_otp_format(cls, value: str) -> str:
        cleaned = value.strip()
        if not _SIX_DIGIT_OTP_RE.match(cleaned):
            raise ValueError("Verification code must be exactly 6 numeric digits.")
        return cleaned


class VerifyEmailResponse(BaseModel):
    user: UserResponse
    admin_notified: bool
    message: str


class ResendOtpRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ResendOtpResponse(BaseModel):
    email_sent: bool
    cooldown_seconds: int
    message: str


class EmailVerificationStatusResponse(BaseModel):
    email_verified: bool
    can_resend: bool
    cooldown_seconds: int
    expires_in_seconds: int


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class AuthSessionResponse(BaseModel):
    user: UserResponse
    message: str


class MessageResponse(BaseModel):
    message: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ResetTokenValidateRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)


class ResetTokenValidateResponse(BaseModel):
    valid: bool
    message: str


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return validate_password_strength(value)

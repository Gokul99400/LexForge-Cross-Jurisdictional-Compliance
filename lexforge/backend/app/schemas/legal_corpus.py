from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


Jurisdiction = Literal["India", "European Union"]
DocumentLifecycleStatus = Literal[
    "UPLOADED", "PROCESSING", "PENDING_REVIEW", "VERIFIED", "REJECTED", "FAILED", "ARCHIVED"
]


class ProvisionSubmission(BaseModel):
    reference: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=10, max_length=20000)
    effective_from: date | None = None
    effective_to: date | None = None

    @field_validator("reference", "text")
    @classmethod
    def trim_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned

    @model_validator(mode="after")
    def valid_effective_range(self):
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("The effective end date must not precede the effective start date.")
        return self


class LegalDocumentSubmission(BaseModel):
    jurisdiction: Jurisdiction
    title: str = Field(min_length=1, max_length=300)
    source_url: HttpUrl
    version: str = Field(min_length=1, max_length=120)
    effective_from: date
    effective_to: date | None = None
    provisions: list[ProvisionSubmission] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def valid_effective_range(self):
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("The effective end date must not precede the effective start date.")
        return self


class DocumentUploadMetadata(BaseModel):
    jurisdiction: Jurisdiction
    title: str = Field(min_length=1, max_length=300)
    source_url: HttpUrl
    version: str = Field(min_length=1, max_length=120)
    authority: str = Field(min_length=1, max_length=200)
    regulatory_category: str = Field(min_length=1, max_length=100)
    document_type: str = Field(min_length=1, max_length=80)
    act_identifier: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    language: str = Field(default="English", min_length=1, max_length=40)
    publication_date: date | None = None
    effective_from: date
    effective_to: date | None = None

    @field_validator("title", "authority", "regulatory_category", "document_type", "act_identifier", "language")
    @classmethod
    def trim_required_metadata(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned

    @field_validator("description")
    @classmethod
    def trim_description(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def valid_effective_range(self):
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("The effective end date must not precede the effective start date.")
        return self


class LegalProvisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reference: str
    section: str | None
    text: str
    page_number: int | None
    page_number_end: int | None
    chunk_index: int | None
    effective_from: date | None
    effective_to: date | None
    verification_status: str


class LegalDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    jurisdiction: str
    title: str
    source_url: str
    version: str
    effective_from: date | None
    effective_to: date | None
    description: str = ""
    authority: str = ""
    regulatory_category: str = ""
    document_type: str = ""
    act_identifier: str | None = None
    publication_date: date | None = None
    language: str = "English"
    verification_status: str
    original_filename: str | None = None
    file_media_type: str | None = None
    file_size_bytes: int | None = None
    uploaded_at: datetime
    verified_by: UUID | None
    verified_at: datetime | None
    provisions: list[LegalProvisionResponse] = Field(default_factory=list)


class LegalDocumentSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    jurisdiction: str
    title: str
    source_url: str
    version: str
    effective_from: date | None
    effective_to: date | None
    description: str = ""
    authority: str = ""
    regulatory_category: str = ""
    document_type: str = ""
    act_identifier: str | None = None
    publication_date: date | None = None
    language: str = "English"
    verification_status: str
    original_filename: str | None = None
    file_size_bytes: int | None = None
    uploaded_at: datetime
    verified_at: datetime | None
    provisions_count: int


class DocumentProcessingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    status: str
    attempt_count: int
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class LegalDocumentAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_id: UUID | None
    action: str
    previous_status: str | None
    new_status: str | None
    comment: str | None
    details: dict
    created_at: datetime


class LegalDocumentListResponse(BaseModel):
    items: list[LegalDocumentSummaryResponse]
    total: int
    page: int
    page_size: int
    status_counts: dict[str, int]


class DocumentUploadResult(BaseModel):
    document: LegalDocumentResponse
    job: DocumentProcessingJobResponse


class DocumentUploadResponse(BaseModel):
    results: list[DocumentUploadResult]


class DocumentDetailResponse(BaseModel):
    document: LegalDocumentResponse
    jobs: list[DocumentProcessingJobResponse]
    audit_events: list[LegalDocumentAuditResponse]


class DocumentReviewRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def trim_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class DocumentRejectRequest(BaseModel):
    comment: str = Field(min_length=5, max_length=2000)

    @field_validator("comment")
    @classmethod
    def require_comment(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Provide a concise reason for rejection or correction.")
        return cleaned


class DocumentMetadataPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    source_url: HttpUrl | None = None
    description: str | None = Field(default=None, max_length=2000)
    authority: str | None = Field(default=None, min_length=1, max_length=200)
    regulatory_category: str | None = Field(default=None, min_length=1, max_length=100)
    document_type: str | None = Field(default=None, min_length=1, max_length=80)
    language: str | None = Field(default=None, min_length=1, max_length=40)
    publication_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None

    @model_validator(mode="after")
    def valid_effective_range(self):
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("The effective end date must not precede the effective start date.")
        return self


class VerifyLegalDocumentRequest(BaseModel):
    confirm_official_source_and_exact_text_reviewed: bool
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("confirm_official_source_and_exact_text_reviewed")
    @classmethod
    def require_confirmation(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Confirm that the official source and exact provision text were reviewed.")
        return value

    @field_validator("comment")
    @classmethod
    def trim_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class VersionHistoryResponse(BaseModel):
    act_identifier: str
    versions: list[LegalDocumentResponse]


class LegalEvidenceSearchResult(BaseModel):
    provision_id: UUID
    jurisdiction: str
    document_name: str
    authority: str
    regulatory_category: str
    act_identifier: str | None
    document_type: str
    provision_reference: str
    exact_text: str
    source_url: str
    document_version: str
    effective_from: date | None
    effective_to: date | None
    page_number: int | None
    page_number_end: int | None
    score: float


class LegalEvidenceSearchResponse(BaseModel):
    query: str
    legal_date: date
    results: list[LegalEvidenceSearchResult]

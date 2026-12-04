from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

Jurisdiction = Literal["India", "European Union"]


class RetrievalDiagnosticsResponse(BaseModel):
    considered_provisions: int
    keyword_results: int
    vector_results: int
    selected_provisions: int
    jurisdictions_searched: list[str]
    filters_applied: dict[str, str | None]
    retrieval_duration_ms: float
    retrieved_references: list[str]
    topics: list[str]
    inferred_jurisdictions: list[str]
    data_categories: list[str]
    purpose: str | None
    missing_verified_jurisdictions: list[str]
    unverified_documents_excluded: int
    unknown_effective_date_count: int
    not_yet_effective_count: int
    expired_count: int
    ranking_strategy: str = "Weighted reciprocal-rank fusion"
    citation_validation_result: Literal["passed", "rejected", "not_run"] = "not_run"


class ConversationCreateRequest(BaseModel):
    jurisdictions: list[Jurisdiction] = Field(default_factory=lambda: ["India", "European Union"], min_length=1, max_length=2)
    regulatory_category: str | None = Field(default=None, max_length=100)

    @field_validator("jurisdictions")
    @classmethod
    def unique_jurisdictions(cls, value: list[Jurisdiction]) -> list[Jurisdiction]:
        if len(set(value)) != len(value):
            raise ValueError("Jurisdictions must be unique.")
        return value


class ChatMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    jurisdictions: list[Jurisdiction] = Field(min_length=1, max_length=2)
    legal_date: date | None = None
    document_id: UUID | None = None
    document_version: str | None = Field(default=None, max_length=120)
    regulatory_category: str | None = Field(default=None, max_length=100)

    @field_validator("content")
    @classmethod
    def non_blank_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be blank.")
        return cleaned

    @field_validator("jurisdictions")
    @classmethod
    def unique_jurisdictions(cls, value: list[Jurisdiction]) -> list[Jurisdiction]:
        if len(set(value)) != len(value):
            raise ValueError("Jurisdictions must be unique.")
        return value

    @field_validator("document_version")
    @classmethod
    def clean_version(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class CitationResponse(BaseModel):
    provision_id: str
    jurisdiction: str
    document_name: str
    authority: str
    regulatory_category: str
    document_type: str
    act_identifier: str | None
    provision_reference: str
    exact_quotation: str
    source_url: str
    document_version: str
    page_number: int | None
    page_number_end: int | None
    effective_date: date | None
    effective_status: str
    evidence_verification_status: str


class ChatAnswerResponse(BaseModel):
    direct_answer: str
    relevant_provisions: list[str] = Field(default_factory=list)
    applicability: str = ""
    comparison: str | None = None
    technical_implications: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    citations: list[CitationResponse] = Field(default_factory=list)
    requires_human_review: bool = True
    retrieval_diagnostics: RetrievalDiagnosticsResponse | None = None


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    answer: ChatAnswerResponse | None
    retrieved_evidence_ids: list[str] = Field(default_factory=list)
    model_configuration: dict[str, Any] = Field(default_factory=dict)
    citation_verification_status: str


class ChatConversationSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    jurisdictions: list[str]
    document_id: UUID | None
    legal_date: date | None
    document_version: str | None
    regulatory_category: str | None
    created_at: datetime
    updated_at: datetime


class ChatConversationResponse(ChatConversationSummaryResponse):
    model_config = ConfigDict(from_attributes=True)

    messages: list[ChatMessageResponse] = Field(default_factory=list)


class CorpusOptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    jurisdiction: str
    title: str
    version: str
    authority: str = ""
    regulatory_category: str = ""
    act_identifier: str | None = None
    effective_from: date | None
    effective_to: date | None

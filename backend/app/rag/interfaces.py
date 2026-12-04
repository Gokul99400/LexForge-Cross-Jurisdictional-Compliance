from dataclasses import dataclass, field
from typing import Any, Protocol
from uuid import UUID


@dataclass(frozen=True)
class LegalProvisionRecord:
    """Canonical statutory provision unit persisted in PostgreSQL/pgvector."""

    document_id: UUID
    jurisdiction: str
    document_title: str
    reference: str
    version: str
    effective_date: str | None
    page_number: int | None
    source_url: str
    text: str
    embedding: list[float] | None = None


@dataclass(frozen=True)
class RetrievedProvision:
    """Hybrid search hit returned from PostgreSQL full-text + pgvector similarity."""

    provision: LegalProvisionRecord
    vector_score: float
    lexical_score: float
    combined_score: float


@dataclass(frozen=True)
class CitationValidationResult:
    """Verification outcome ensuring LLM quotes match stored statutory provisions."""

    provision_reference: str
    quoted_text: str
    exact_match: bool
    source_verified: bool
    notes: str | None = None


@dataclass(frozen=True)
class AgentAnalysisResult:
    """Structured regulatory conflict analysis grounded strictly in retrieved provisions."""

    summary: str
    evidence: list[RetrievedProvision] = field(default_factory=list)
    citations: list[CitationValidationResult] = field(default_factory=list)
    requires_human_review: bool = True


class LegalDocumentIngestor(Protocol):
    """Extension point: parse, normalize, and chunk statutory PDFs/HTML into provisions."""

    def ingest(self, source_bytes: bytes, metadata: dict[str, Any]) -> list[LegalProvisionRecord]:
        ...


class LegalProvisionStore(Protocol):
    """Extension point: persist legal documents, provisions, and vector embeddings in PostgreSQL/pgvector."""

    def save_provisions(self, provisions: list[LegalProvisionRecord]) -> int:
        ...

    def get_by_reference(self, document_id: UUID, reference: str) -> LegalProvisionRecord | None:
        ...


class EmbeddingGenerator(Protocol):
    """Extension point: compute text embeddings server-side for statutory provisions and queries."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        ...


class HybridRetriever(Protocol):
    """Extension point: retrieve statutory provisions from PostgreSQL/pgvector via BM25 + cosine similarity."""

    def retrieve(
        self,
        query: str,
        *,
        jurisdictions: list[str] | None = None,
        top_k: int = 10,
    ) -> list[RetrievedProvision]:
        ...


class CitationValidator(Protocol):
    """Extension point: verify every generated statutory quotation against stored provision records."""

    def validate(
        self,
        quoted_text: str,
        provision: LegalProvisionRecord,
    ) -> CitationValidationResult:
        ...


class RegulatoryAgentOrchestrator(Protocol):
    """Extension point: orchestrate server-side Gemini calls grounded in retrieved pgvector provisions."""

    def analyze_feature(
        self,
        feature_spec: dict[str, Any],
        retrieved_provisions: list[RetrievedProvision],
    ) -> AgentAnalysisResult:
        ...

import hashlib
import time
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timezone
from uuid import UUID

from google import genai
from google.genai import types
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import Settings
from app.models.legal_corpus import LegalDocument, LegalProvision
from app.services.query_understanding_service import understand_query

EMBEDDING_DIMENSION = 768


class RetrievalProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class RetrievedEvidence:
    provision: LegalProvision
    score: float


@dataclass(frozen=True)
class RetrievalDiagnostics:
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


def normalize_embedding_text(text: str) -> str:
    """Normalize only the embedding input; the source quotation remains unchanged."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def embed_texts(texts: list[str], settings: Settings, *, task_type: str) -> list[list[float]]:
    if not settings.GEMINI_API_KEY:
        raise RetrievalProviderError("The legal assistant's Gemini service is not configured.")
    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        result = client.models.embed_content(
            model=settings.GEMINI_EMBEDDING_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(
                task_type=task_type,
                output_dimensionality=EMBEDDING_DIMENSION,
            ),
        )
        embeddings = [list(item.values or []) for item in (result.embeddings or [])]
        if len(embeddings) != len(texts) or any(
            len(item) != EMBEDDING_DIMENSION for item in embeddings
        ):
            raise RetrievalProviderError("The embedding provider returned an unsupported vector dimension.")
        return embeddings
    except RetrievalProviderError:
        raise
    except Exception as exc:
        raise RetrievalProviderError("The legal evidence retrieval provider is temporarily unavailable.") from exc


def prepare_provision_embeddings(
    provisions: list[LegalProvision],
    settings: Settings,
) -> int:
    """Embed changed provisions before a reviewer makes them retrieval-eligible."""
    pending: list[tuple[LegalProvision, str, str]] = []
    for provision in provisions:
        normalized = normalize_embedding_text(provision.text)
        content_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        if (
            provision.embedding is not None
            and provision.embedding_model == settings.GEMINI_EMBEDDING_MODEL
            and provision.embedding_dimension == EMBEDDING_DIMENSION
            and provision.embedding_content_hash == content_hash
        ):
            continue
        if not normalized:
            raise RetrievalProviderError("A legal provision has no text to embed.")
        pending.append((provision, normalized, content_hash))

    if not pending:
        return 0

    vectors: list[list[float]] = []
    for start in range(0, len(pending), 32):
        batch = pending[start : start + 32]
        vectors.extend(
            embed_texts([item[1] for item in batch], settings, task_type="RETRIEVAL_DOCUMENT")
        )
    if len(vectors) != len(pending):
        raise RetrievalProviderError("The embedding provider returned an incomplete provision batch.")

    now = datetime.now(timezone.utc)
    for (provision, _normalized, content_hash), vector in zip(pending, vectors, strict=True):
        provision.embedding = vector
        provision.embedding_model = settings.GEMINI_EMBEDDING_MODEL
        provision.embedding_dimension = EMBEDDING_DIMENSION
        provision.embedding_content_hash = content_hash
        provision.embedding_created_at = now
    return len(pending)


def _apply_document_filters(
    query,
    *,
    document_id: UUID | None,
    document_version: str | None,
    regulatory_category: str | None,
):
    if document_id:
        query = query.where(LegalDocument.id == document_id)
    if document_version:
        query = query.where(LegalDocument.version == document_version)
    if regulatory_category:
        query = query.where(LegalDocument.regulatory_category == regulatory_category)
    return query


def _count(db: Session, query) -> int:
    return int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)


def retrieve_provisions(
    db: Session,
    query: str,
    *,
    recent_user_messages: list[str],
    jurisdictions: list[str],
    legal_date: date,
    document_id: UUID | None,
    document_version: str | None,
    regulatory_category: str | None = None,
    settings: Settings,
    top_k: int | None = None,
) -> tuple[list[RetrievedEvidence], list[str], RetrievalDiagnostics]:
    started = time.perf_counter()
    understood = understand_query(query, recent_user_messages)
    filters = {
        "document_id": str(document_id) if document_id else None,
        "document_version": document_version,
        "regulatory_category": regulatory_category,
        "legal_date": legal_date.isoformat(),
        "top_k": str(top_k or settings.RAG_TOP_K),
        "candidate_limit": str(settings.RAG_CANDIDATE_LIMIT),
        "minimum_cosine_similarity": str(settings.RAG_MIN_COSINE_SIMILARITY),
        "keyword_weight": str(settings.RAG_KEYWORD_WEIGHT),
        "vector_weight": str(settings.RAG_VECTOR_WEIGHT),
    }

    base = (
        select(LegalProvision)
        .join(LegalDocument, LegalProvision.document_id == LegalDocument.id)
        .options(joinedload(LegalProvision.document))
        .where(
            LegalProvision.verification_status == "VERIFIED",
            LegalDocument.verification_status == "VERIFIED",
            LegalDocument.jurisdiction.in_(jurisdictions),
        )
    )
    base = _apply_document_filters(
        base,
        document_id=document_id,
        document_version=document_version,
        regulatory_category=regulatory_category,
    )
    considered = _count(db, base)

    verified_documents = select(LegalDocument.jurisdiction).where(
        LegalDocument.verification_status == "VERIFIED",
        LegalDocument.jurisdiction.in_(jurisdictions),
    )
    verified_documents = _apply_document_filters(
        verified_documents,
        document_id=document_id,
        document_version=document_version,
        regulatory_category=regulatory_category,
    )
    found_jurisdictions = set(db.scalars(verified_documents).all())
    missing_jurisdictions = [item for item in jurisdictions if item not in found_jurisdictions]

    unverified_documents = select(LegalDocument.id).where(
        LegalDocument.verification_status != "VERIFIED",
        LegalDocument.jurisdiction.in_(jurisdictions),
    )
    unverified_documents = _apply_document_filters(
        unverified_documents,
        document_id=document_id,
        document_version=document_version,
        regulatory_category=regulatory_category,
    )
    unverified_count = _count(db, unverified_documents)

    unknown_effective_dates = _count(
        db,
        base.where(LegalDocument.effective_from.is_(None)),
    )
    not_yet_effective = _count(
        db,
        base.where(
            or_(
                LegalDocument.effective_from > legal_date,
                LegalProvision.effective_from > legal_date,
            )
        ),
    )
    expired = _count(
        db,
        base.where(
            or_(
                LegalDocument.effective_to < legal_date,
                LegalProvision.effective_to < legal_date,
            )
        ),
    )

    effective = base.where(
        LegalDocument.effective_from.is_not(None),
        LegalDocument.effective_from <= legal_date,
        or_(LegalDocument.effective_to.is_(None), LegalDocument.effective_to >= legal_date),
        or_(LegalProvision.effective_from.is_(None), LegalProvision.effective_from <= legal_date),
        or_(LegalProvision.effective_to.is_(None), LegalProvision.effective_to >= legal_date),
    )
    effective_count = _count(db, effective)
    diagnostics = RetrievalDiagnostics(
        considered_provisions=considered,
        keyword_results=0,
        vector_results=0,
        selected_provisions=0,
        jurisdictions_searched=list(jurisdictions),
        filters_applied=filters,
        retrieval_duration_ms=0.0,
        retrieved_references=[],
        topics=understood.topics,
        inferred_jurisdictions=understood.inferred_jurisdictions,
        data_categories=understood.data_categories,
        purpose=understood.purpose,
        missing_verified_jurisdictions=missing_jurisdictions,
        unverified_documents_excluded=unverified_count,
        unknown_effective_date_count=unknown_effective_dates,
        not_yet_effective_count=not_yet_effective,
        expired_count=expired,
    )
    if effective_count == 0:
        diagnostics = RetrievalDiagnostics(
            **{
                **diagnostics.__dict__,
                "retrieval_duration_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        )
        return [], understood.topics, diagnostics

    vector = embed_texts(
        [understood.retrieval_query],
        settings,
        task_type="RETRIEVAL_QUERY",
    )[0]
    ts_query = func.websearch_to_tsquery("english", understood.keyword_query)
    document_vector = func.to_tsvector("english", LegalProvision.text)
    lexical_rank = func.ts_rank_cd(document_vector, ts_query)
    lexical_query = effective.where(
        or_(
            document_vector.op("@@")(ts_query),
            LegalProvision.reference.ilike(f"%{query.strip()}%"),
        )
    )
    lexical_rows = db.scalars(
        lexical_query.order_by(lexical_rank.desc(), LegalProvision.id.asc()).limit(settings.RAG_CANDIDATE_LIMIT)
    ).all()

    distance = LegalProvision.embedding.cosine_distance(vector)
    semantic_rows = db.execute(
        effective.where(
            LegalProvision.embedding.is_not(None),
            LegalProvision.embedding_model == settings.GEMINI_EMBEDDING_MODEL,
            LegalProvision.embedding_dimension == EMBEDDING_DIMENSION,
            distance <= 1 - settings.RAG_MIN_COSINE_SIMILARITY,
        )
        .order_by(distance.asc(), LegalProvision.id.asc())
        .limit(settings.RAG_CANDIDATE_LIMIT)
    ).all()

    reciprocal_scores: dict[UUID, float] = {}
    provisions: dict[UUID, LegalProvision] = {}
    for rank, provision in enumerate(lexical_rows, start=1):
        provisions[provision.id] = provision
        reciprocal_scores[provision.id] = reciprocal_scores.get(provision.id, 0.0) + (
            settings.RAG_KEYWORD_WEIGHT / (settings.RAG_RRF_K + rank)
        )
    for rank, row in enumerate(semantic_rows, start=1):
        provision = row[0]
        provisions[provision.id] = provision
        reciprocal_scores[provision.id] = reciprocal_scores.get(provision.id, 0.0) + (
            settings.RAG_VECTOR_WEIGHT / (settings.RAG_RRF_K + rank)
        )

    selected_ids = sorted(
        reciprocal_scores,
        key=lambda item: (-reciprocal_scores[item], str(item)),
    )[
        : top_k or settings.RAG_TOP_K
    ]
    results = [RetrievedEvidence(provision=provisions[item], score=reciprocal_scores[item]) for item in selected_ids]
    diagnostics = RetrievalDiagnostics(
        considered_provisions=considered,
        keyword_results=len(lexical_rows),
        vector_results=len(semantic_rows),
        selected_provisions=len(results),
        jurisdictions_searched=list(jurisdictions),
        filters_applied=filters,
        retrieval_duration_ms=round((time.perf_counter() - started) * 1000, 2),
        retrieved_references=[
            f"{item.provision.document.title} · {item.provision.document.version} · {item.provision.reference}"
            for item in results
        ],
        topics=understood.topics,
        inferred_jurisdictions=understood.inferred_jurisdictions,
        data_categories=understood.data_categories,
        purpose=understood.purpose,
        missing_verified_jurisdictions=missing_jurisdictions,
        unverified_documents_excluded=unverified_count,
        unknown_effective_date_count=unknown_effective_dates,
        not_yet_effective_count=not_yet_effective,
        expired_count=expired,
    )
    return results, understood.topics, diagnostics

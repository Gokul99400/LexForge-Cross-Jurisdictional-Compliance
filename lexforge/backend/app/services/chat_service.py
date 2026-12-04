import re
import uuid
from dataclasses import asdict
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.chat_agent import generate_legal_answer
from app.config import Settings
from app.models.chat import ChatConversation, ChatMessage
from app.models.legal_corpus import LegalProvision
from app.schemas.chat import ChatAnswerResponse, CitationResponse, RetrievalDiagnosticsResponse
from app.services.citation_validator import validate_citations
from app.services.response_validator import (
    INSUFFICIENT_EVIDENCE,
    GeneratedLegalAnswer,
    citation_proposals,
    answer_requires_review,
    referenced_evidence,
)
from app.services.retrieval_service import RetrievalDiagnostics, retrieve_provisions

_OBVIOUS_IDENTIFIER = re.compile(
    r"\b(?:mrn|medical record number|patient id|aadhaar|passport number|ssn)\s*(?:is|:|#)\s*[a-z0-9-]{4,}\b",
    re.IGNORECASE,
)
_EMAIL_ADDRESS = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_PHONE_NUMBER = re.compile(r"(?<!\w)(?:\+?\d[\s().-]*){10,15}(?!\w)")
_LABELLED_PERSONAL_DATA = re.compile(
    r"\b(?:patient name|date of birth|dob)\s*(?:is|:|=)\s*[a-z0-9./-]{3,}\b",
    re.IGNORECASE,
)


class SensitiveInputError(ValueError):
    pass


def _validate_demo_input(content: str) -> None:
    if (
        _EMAIL_ADDRESS.search(content)
        or _OBVIOUS_IDENTIFIER.search(content)
        or _PHONE_NUMBER.search(content)
        or _LABELLED_PERSONAL_DATA.search(content)
    ):
        raise SensitiveInputError("Please remove personal identifiers or real patient information before sending.")


def _insufficient_answer(
    diagnostics: RetrievalDiagnostics,
    *,
    citation_validation_result: str = "not_run",
) -> ChatAnswerResponse:
    missing_facts = [
        f"No verified corpus document was found for {jurisdiction}."
        for jurisdiction in diagnostics.missing_verified_jurisdictions
    ]
    if diagnostics.unknown_effective_date_count:
        missing_facts.append(
            f"{diagnostics.unknown_effective_date_count} verified provision(s) have unknown effective dates and were excluded."
        )
    if diagnostics.unverified_documents_excluded:
        missing_facts.append(
            f"{diagnostics.unverified_documents_excluded} unverified document(s) were excluded from legal evidence."
        )
    if diagnostics.topics:
        missing_facts.append(
            "The verified corpus did not provide sufficient evidence for these identified topics: "
            + ", ".join(diagnostics.topics)
            + "."
        )
    if not missing_facts:
        missing_facts.append("The verified corpus returned no evidence meeting the selected filters and relevance threshold.")
    return ChatAnswerResponse(
        direct_answer=INSUFFICIENT_EVIDENCE,
        missing_facts=missing_facts,
        requires_human_review=True,
        retrieval_diagnostics=RetrievalDiagnosticsResponse(
            **asdict(diagnostics),
            citation_validation_result=citation_validation_result,
        ),
    )


def _build_answer(
    generated: GeneratedLegalAnswer,
    evidence: list[LegalProvision],
    legal_date: date,
    jurisdictions: list[str],
    document_id: uuid.UUID | None,
    document_version: str | None,
    diagnostics: RetrievalDiagnostics,
) -> tuple[ChatAnswerResponse, bool]:
    evidence_by_id = {str(item.id): item for item in evidence}
    referenced_ids = referenced_evidence(generated)
    if not referenced_ids or answer_requires_review(generated, set(evidence_by_id)):
        return _insufficient_answer(diagnostics, citation_validation_result="rejected"), False
    verified_citations, validation = validate_citations(
        citation_proposals(generated),
        evidence_by_id,
        referenced_ids,
        legal_date,
        jurisdictions,
        str(document_id) if document_id else None,
        document_version,
    )
    if not validation.valid:
        return _insufficient_answer(diagnostics, citation_validation_result="rejected"), False

    citations = [
        CitationResponse(
            provision_id=str(proposal.provision_id),
            jurisdiction=provision.document.jurisdiction,
            document_name=provision.document.title,
            authority=provision.document.authority,
            regulatory_category=provision.document.regulatory_category,
            document_type=provision.document.document_type,
            act_identifier=provision.document.act_identifier,
            provision_reference=provision.reference,
            exact_quotation=proposal.exact_quotation,
            source_url=provision.document.source_url,
            document_version=provision.document.version,
            page_number=provision.page_number,
            page_number_end=provision.page_number_end,
            effective_date=provision.effective_from or provision.document.effective_from,
            effective_status=f"Verified effective on {legal_date.isoformat()}",
            evidence_verification_status="Verified",
        )
        for proposal, provision in verified_citations
    ]
    answer = ChatAnswerResponse(
        direct_answer=generated.direct_answer.text,
        relevant_provisions=[item.text for item in generated.relevant_provisions],
        applicability=generated.applicability.text,
        comparison=generated.comparison.text if generated.comparison else None,
        technical_implications=[item.text for item in generated.technical_implications],
        assumptions=generated.assumptions,
        missing_facts=generated.missing_facts,
        follow_up_questions=generated.follow_up_questions,
        citations=citations,
        requires_human_review=True,
        retrieval_diagnostics=RetrievalDiagnosticsResponse(
            **asdict(diagnostics),
            citation_validation_result="passed",
        ),
    )
    return answer, True


def process_user_message(
    db: Session,
    conversation: ChatConversation,
    *,
    user_id: uuid.UUID,
    content: str,
    jurisdictions: list[str],
    document_id: uuid.UUID | None,
    legal_date: date | None,
    document_version: str | None,
    regulatory_category: str | None,
    settings: Settings,
) -> ChatMessage:
    _validate_demo_input(content)
    applicable_date = legal_date or date.today()
    conversation.jurisdictions = jurisdictions
    conversation.document_id = document_id
    conversation.legal_date = legal_date
    conversation.document_version = document_version
    conversation.regulatory_category = regulatory_category
    conversation.updated_at = datetime.now(timezone.utc)
    if conversation.title == "New conversation":
        conversation.title = content[:157] + ("..." if len(content) > 160 else "")

    user_message = ChatMessage(
        conversation_id=conversation.id,
        user_id=user_id,
        role="user",
        content=content,
        retrieved_evidence_ids=[],
        model_configuration={},
        citation_verification_status="not_applicable",
    )
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    history = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation.id, ChatMessage.user_id == user_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(12)
    ).all()
    history = list(reversed(history))
    recent_user_messages = [item.content for item in history[:-1] if item.role == "user"][-4:]
    recent_context = [{"role": item.role, "content": item.content} for item in history[:-1]]

    retrieved, _, diagnostics = retrieve_provisions(
        db,
        content,
        recent_user_messages=recent_user_messages,
        jurisdictions=jurisdictions,
        legal_date=applicable_date,
        document_id=document_id,
        document_version=document_version,
        regulatory_category=regulatory_category,
        settings=settings,
    )

    verification_status = "insufficient_evidence"
    model_configuration = {
        "provider": "google_gemini",
        "generation_model": settings.GEMINI_MODEL,
        "embedding_model": settings.GEMINI_EMBEDDING_MODEL,
        "embedding_dimension": 768,
        "retrieval": "weighted_reciprocal_rank_fusion_postgresql_full_text_and_pgvector",
        "top_k": settings.RAG_TOP_K,
        "candidate_limit": settings.RAG_CANDIDATE_LIMIT,
        "minimum_cosine_similarity": settings.RAG_MIN_COSINE_SIMILARITY,
        "legal_date": applicable_date.isoformat(),
        "jurisdictions": jurisdictions,
        "document_version": document_version,
        "regulatory_category": regulatory_category,
    }

    if retrieved:
        generated = generate_legal_answer(
            query=content,
            evidence=retrieved,
            recent_context=recent_context,
            settings=settings,
        )
        provisions = [item.provision for item in retrieved]
        answer, valid = _build_answer(
            generated,
            provisions,
            applicable_date,
            jurisdictions,
            document_id,
            document_version,
            diagnostics,
        )
        verification_status = "verified" if valid else "rejected"
    else:
        answer = _insufficient_answer(diagnostics)

    assistant_message = ChatMessage(
        conversation_id=conversation.id,
        user_id=user_id,
        role="assistant",
        content=answer.direct_answer,
        answer=answer.model_dump(mode="json"),
        retrieved_evidence_ids=[str(item.provision.id) for item in retrieved],
        model_configuration=model_configuration,
        citation_verification_status=verification_status,
    )
    db.add(assistant_message)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(assistant_message)
    return assistant_message

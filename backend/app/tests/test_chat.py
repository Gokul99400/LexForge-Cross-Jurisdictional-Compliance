from datetime import date
from uuid import uuid4

from app.agents.chat_agent import ChatGenerationError
from app.config import get_settings
from app.core.security import create_access_token
from app.models.chat import ChatMessage
from app.models.legal_corpus import LegalDocument, LegalProvision
from app.models.user import AccountStatus, User, UserRole
from app.services import chat_service, retrieval_service
from app.services.citation_validator import CitationProposal, validate_citations
from app.services.query_understanding_service import understand_query
from app.services.response_validator import GeneratedLegalAnswer, GroundedClaim, ProposedCitation
from app.tests.test_auth import create_approved_user, login_user


def _empty_diagnostics(jurisdictions=None):
    return retrieval_service.RetrievalDiagnostics(
        considered_provisions=0,
        keyword_results=0,
        vector_results=0,
        selected_provisions=0,
        jurisdictions_searched=jurisdictions or [],
        filters_applied={},
        retrieval_duration_ms=0.1,
        retrieved_references=[],
        topics=[],
        inferred_jurisdictions=jurisdictions or [],
        data_categories=[],
        purpose=None,
        missing_verified_jurisdictions=[],
        unverified_documents_excluded=0,
        unknown_effective_date_count=0,
        not_yet_effective_count=0,
        expired_count=0,
    )


def _csrf_headers(client):
    settings = get_settings()
    return {settings.CSRF_HEADER_NAME: client.cookies.get(settings.CSRF_COOKIE_NAME)}


def _verified_provision(
    *,
    jurisdiction="India",
    text="Exact statutory text for verified evidence.",
    version="v1",
    regulatory_category="Data protection",
):
    document = LegalDocument(
        id=uuid4(),
        jurisdiction=jurisdiction,
        title="Verified demonstration statute",
        source_url="https://example.gov/legal",
        version=version,
        effective_from=date(2020, 1, 1),
        verification_status="VERIFIED",
        authority="Test legal authority",
        regulatory_category=regulatory_category,
        document_type="Regulation",
        act_identifier=f"TEST-{uuid4()}",
    )
    provision = LegalProvision(
        id=uuid4(),
        document_id=document.id,
        reference="Section 1",
        text=text,
        verification_status="VERIFIED",
        document=document,
    )
    return provision


def _generated_answer(provision, quote):
    evidence_id = str(provision.id)
    claim = GroundedClaim(
        text="The supplied provision is relevant to the question.",
        evidence_ids=[evidence_id],
    )
    return GeneratedLegalAnswer(
        direct_answer=claim,
        relevant_provisions=[claim],
        applicability=claim,
        citations=[ProposedCitation(provision_id=evidence_id, exact_quotation=quote)],
    )


def test_citation_validation_requires_exact_quote_and_effective_date():
    provision = _verified_provision()
    provision_id = str(provision.id)
    evidence = {provision_id: provision}
    proposal = CitationProposal(provision_id, "Exact statutory text")

    valid, result = validate_citations(
        [proposal], evidence, {provision_id}, date(2026, 1, 1), ["India"], None, None
    )
    assert result.valid is True
    assert valid[0][1] is provision

    _, incorrect_quote = validate_citations(
        [CitationProposal(provision_id, "Invented statutory quotation")],
        evidence,
        {provision_id},
        date(2026, 1, 1),
        ["India"],
        None,
        None,
    )
    assert incorrect_quote.valid is False

    _, expired = validate_citations(
        [proposal], evidence, {provision_id}, date(2019, 1, 1), ["India"], None, None
    )
    assert expired.valid is False

    _, wrong_jurisdiction = validate_citations(
        [proposal], evidence, {provision_id}, date(2026, 1, 1), ["European Union"], None, None
    )
    assert wrong_jurisdiction.valid is False

    _, wrong_version = validate_citations(
        [proposal], evidence, {provision_id}, date(2026, 1, 1), ["India"], None, "v2"
    )
    assert wrong_version.valid is False


def test_citation_validation_rejects_unretrieved_evidence():
    provision = _verified_provision()
    result_set, result = validate_citations(
        [CitationProposal(str(provision.id), "Exact statutory text")],
        {str(provision.id): provision},
        {str(uuid4())},
        date(2026, 1, 1),
        ["India"],
        None,
        None,
    )
    assert not result.valid
    assert result_set == []


def test_follow_up_query_uses_prior_user_question_as_context():
    understood = understand_query(
        "And what safeguards?",
        ["What requirements apply to processing patient health data?"],
    )
    assert "patient health data" in understood.retrieval_query
    assert "security safeguards" in understood.topics


def test_query_understanding_extracts_demo_context_without_changing_user_filters():
    understood = understand_query(
        "Can an authorised doctor in Germany access patient medical records stored in India?",
        [],
    )
    assert understood.inferred_jurisdictions == ["India", "European Union"]
    assert understood.data_categories == ["Personal data", "Health data"]
    assert understood.purpose == "International healthcare consultation"


def test_chat_conversation_persists_insufficient_evidence_and_is_user_scoped(
    client, db_session, monkeypatch
):
    first_user = create_approved_user(db_session, email="chat-owner@medibridge.example")
    second_user = create_approved_user(db_session, email="other-owner@medibridge.example")
    monkeypatch.setattr(
        chat_service,
        "retrieve_provisions",
        lambda *_args, **_kwargs: ([], [], _empty_diagnostics(["India"])),
    )

    assert login_user(client, first_user.email).status_code == 200
    headers = _csrf_headers(client)
    created = client.post(
        "/api/chat/conversations",
        json={"jurisdictions": ["India", "European Union"]},
        headers=headers,
    )
    assert created.status_code == 201
    conversation_id = created.json()["id"]

    sent = client.post(
        f"/api/chat/conversations/{conversation_id}/messages",
        json={
            "content": "What verified legal provisions cover patient data?",
            "jurisdictions": ["India"],
            "legal_date": "2026-01-01",
        },
        headers=headers,
    )
    assert sent.status_code == 201
    assert sent.json()["answer"]["direct_answer"] == (
        "I could not find sufficient verified legal evidence in the current LexForge corpus to answer this question reliably."
    )
    assert sent.json()["citation_verification_status"] == "insufficient_evidence"

    stored = client.get(f"/api/chat/conversations/{conversation_id}/messages")
    assert stored.status_code == 200
    assert [item["role"] for item in stored.json()] == ["user", "assistant"]

    assert login_user(client, second_user.email).status_code == 200
    assert client.get(f"/api/chat/conversations/{conversation_id}").status_code == 404
    assert client.get("/api/chat/conversations").json() == []


def test_unapproved_user_cannot_create_chat_conversation(client, db_session):
    pending = User(
        full_name="Pending User",
        email="pending-chat@medibridge.example",
        organisation="MediBridge International Healthcare",
        password_hash="unused",
        role=UserRole.ANALYST,
        account_status=AccountStatus.PENDING_APPROVAL,
    )
    db_session.add(pending)
    db_session.commit()
    token = create_access_token(pending.id, pending.role.value, get_settings())
    response = client.post(
        "/api/chat/conversations",
        json={"jurisdictions": ["India"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_retrieval_filters_verified_provisions_by_jurisdiction_and_effective_date(
    db_session, monkeypatch
):
    active_india = _verified_provision(jurisdiction="India")
    active_eu = _verified_provision(jurisdiction="European Union")
    expired = _verified_provision(jurisdiction="India")
    expired.document.version = "expired"
    expired.document.effective_to = date(2024, 12, 31)
    for provision in (active_india, active_eu, expired):
        provision.embedding = [1.0] + [0.0] * 767
        provision.embedding_model = get_settings().GEMINI_EMBEDDING_MODEL
        provision.embedding_dimension = 768
        provision.embedding_content_hash = "test-content-hash"
        db_session.add(provision.document)
    db_session.commit()
    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: [[1.0] + [0.0] * 767 for _ in texts],
    )

    results, _, diagnostics = retrieval_service.retrieve_provisions(
        db_session,
        "patient data legal requirements",
        recent_user_messages=[],
        jurisdictions=["India"],
        legal_date=date(2026, 1, 1),
        document_id=active_india.document.id,
        document_version="v1",
        settings=get_settings(),
    )
    assert results
    assert all(item.provision.document.jurisdiction == "India" for item in results)
    assert all(item.provision.document.id == active_india.document.id for item in results)
    assert diagnostics.considered_provisions == 1
    assert diagnostics.vector_results == 1
    assert diagnostics.selected_provisions == len(results)


def test_retrieval_filters_by_regulatory_category(db_session, monkeypatch):
    gdpr = _verified_provision(
        jurisdiction="European Union",
        regulatory_category="GDPR",
        text="Verified patient health data requirements are covered by this provision.",
    )
    other_framework = _verified_provision(jurisdiction="European Union", regulatory_category="Cybersecurity")
    for provision in (gdpr, other_framework):
        provision.embedding = [1.0] + [0.0] * 767
        provision.embedding_model = get_settings().GEMINI_EMBEDDING_MODEL
        provision.embedding_dimension = 768
        provision.embedding_content_hash = "test-content-hash"
        db_session.add(provision.document)
    db_session.commit()
    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: [[1.0] + [0.0] * 767 for _ in texts],
    )

    results, _, diagnostics = retrieval_service.retrieve_provisions(
        db_session,
        "verified patient data requirements",
        recent_user_messages=[],
        jurisdictions=["European Union"],
        legal_date=date(2026, 1, 1),
        document_id=None,
        document_version=None,
        regulatory_category="GDPR",
        settings=get_settings(),
    )
    assert results
    assert {item.provision.document.regulatory_category for item in results} == {"GDPR"}
    assert diagnostics.keyword_results >= 1
    assert diagnostics.vector_results >= 1


def test_retrieval_excludes_unknown_future_and_expired_effective_dates(db_session, monkeypatch):
    active = _verified_provision(jurisdiction="India")
    future = _verified_provision(jurisdiction="India")
    future.document.effective_from = date(2027, 1, 1)
    expired = _verified_provision(jurisdiction="India")
    expired.document.effective_to = date(2024, 12, 31)
    unknown = _verified_provision(jurisdiction="India")
    unknown.document.effective_from = None
    pending = _verified_provision(jurisdiction="India")
    pending.document.verification_status = "PENDING_REVIEW"
    pending.verification_status = "PENDING_REVIEW"
    rejected = _verified_provision(jurisdiction="India")
    rejected.document.verification_status = "REJECTED"
    rejected.verification_status = "REJECTED"
    unverified_provision = _verified_provision(jurisdiction="India")
    unverified_provision.verification_status = "PENDING_REVIEW"

    for provision in (
        active,
        future,
        expired,
        unknown,
        pending,
        rejected,
        unverified_provision,
    ):
        provision.embedding = [1.0] + [0.0] * 767
        provision.embedding_model = get_settings().GEMINI_EMBEDDING_MODEL
        provision.embedding_dimension = 768
        provision.embedding_content_hash = "test-content-hash"
        db_session.add(provision.document)
    db_session.commit()
    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: [[1.0] + [0.0] * 767 for _ in texts],
    )

    results, _, diagnostics = retrieval_service.retrieve_provisions(
        db_session,
        "Exact statutory text",
        recent_user_messages=[],
        jurisdictions=["India"],
        legal_date=date(2026, 1, 1),
        document_id=None,
        document_version=None,
        settings=get_settings(),
    )

    assert [item.provision.id for item in results] == [active.id]
    assert diagnostics.considered_provisions == 4
    assert diagnostics.not_yet_effective_count == 1
    assert diagnostics.expired_count == 1
    assert diagnostics.unknown_effective_date_count == 1
    assert diagnostics.unverified_documents_excluded == 2


def test_legal_corpus_requires_human_verification_before_assistant_visibility(
    client, db_session, monkeypatch
):
    admin = create_approved_user(
        db_session,
        email="corpus-admin@medibridge.example",
        role=UserRole.ADMIN,
    )
    assert login_user(client, admin.email).status_code == 200
    headers = _csrf_headers(client)
    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: [[1.0] + [0.0] * 767 for _ in texts],
    )
    submission = client.post(
        "/api/legal-corpus/documents",
        headers=headers,
        json={
            "jurisdiction": "European Union",
            "title": "Official demonstration regulation",
            "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/",
            "version": "2026-01",
            "effective_from": "2026-01-01",
            "provisions": [
                {
                    "reference": "Article 1",
                    "text": "Exact text copied from an official legal source for reviewer validation.",
                }
            ],
        },
    )
    assert submission.status_code == 201
    document = submission.json()
    assert document["verification_status"] == "PENDING_REVIEW"
    assert document["provisions"][0]["verification_status"] == "PENDING_REVIEW"
    assert client.get("/api/chat/corpus").json() == []

    verified = client.post(
        f"/api/legal-corpus/documents/{document['id']}/verify",
        headers=headers,
        json={"confirm_official_source_and_exact_text_reviewed": True},
    )
    assert verified.status_code == 200
    assert verified.json()["verification_status"] == "VERIFIED"
    assert verified.json()["provisions"][0]["verification_status"] == "VERIFIED"
    assert client.get("/api/chat/corpus").json()[0]["version"] == "2026-01"


def test_gemini_failure_is_returned_as_gateway_error_and_user_message_is_saved(
    client, db_session, monkeypatch
):
    user = create_approved_user(db_session, email="chat-gemini-failure@medibridge.example")
    assert login_user(client, user.email).status_code == 200
    headers = _csrf_headers(client)
    conversation = client.post(
        "/api/chat/conversations",
        json={"jurisdictions": ["India"]},
        headers=headers,
    ).json()
    provision = _verified_provision()
    monkeypatch.setattr(
        chat_service,
        "retrieve_provisions",
        lambda *_args, **_kwargs: (
            [retrieval_service.RetrievedEvidence(provision, 1.0)],
            [],
            retrieval_service.RetrievalDiagnostics(
                considered_provisions=1,
                keyword_results=1,
                vector_results=1,
                selected_provisions=1,
                jurisdictions_searched=["India"],
                filters_applied={},
                retrieval_duration_ms=1.0,
                retrieved_references=["Section 1"],
                topics=[],
                inferred_jurisdictions=[],
                data_categories=[],
                purpose=None,
                missing_verified_jurisdictions=[],
                unverified_documents_excluded=0,
                unknown_effective_date_count=0,
                not_yet_effective_count=0,
                expired_count=0,
            ),
        ),
    )
    def fail_generation(**_kwargs):
        raise ChatGenerationError("Gemini failed")

    monkeypatch.setattr(chat_service, "generate_legal_answer", fail_generation)

    response = client.post(
        f"/api/chat/conversations/{conversation['id']}/messages",
        json={"content": "Explain the relevant requirement.", "jurisdictions": ["India"]},
        headers=headers,
    )
    assert response.status_code == 502
    assert db_session.query(ChatMessage).filter_by(conversation_id=conversation["id"], role="user").count() == 1


def test_chat_returns_citation_validated_answer_and_retrieval_diagnostics(
    client, db_session, monkeypatch
):
    user = create_approved_user(db_session, email="chat-grounded-answer@medibridge.example")
    assert login_user(client, user.email).status_code == 200
    headers = _csrf_headers(client)
    conversation = client.post(
        "/api/chat/conversations",
        json={"jurisdictions": ["India"]},
        headers=headers,
    ).json()
    provision = _verified_provision(text="Exact statutory text for verified evidence.")
    diagnostics = _empty_diagnostics(["India"])
    diagnostics = retrieval_service.RetrievalDiagnostics(
        **{
            **diagnostics.__dict__,
            "considered_provisions": 1,
            "keyword_results": 1,
            "vector_results": 1,
            "selected_provisions": 1,
            "retrieved_references": ["Verified demonstration statute · v1 · Section 1"],
        }
    )
    monkeypatch.setattr(
        chat_service,
        "retrieve_provisions",
        lambda *_args, **_kwargs: (
            [retrieval_service.RetrievedEvidence(provision, 0.02)],
            ["health data"],
            diagnostics,
        ),
    )
    monkeypatch.setattr(
        chat_service,
        "generate_legal_answer",
        lambda **_kwargs: _generated_answer(provision, "Exact statutory text"),
    )

    response = client.post(
        f"/api/chat/conversations/{conversation['id']}/messages",
        json={"content": "What does this provision require?", "jurisdictions": ["India"]},
        headers=headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["citation_verification_status"] == "verified"
    assert body["retrieved_evidence_ids"] == [str(provision.id)]
    assert body["answer"]["citations"][0]["exact_quotation"] == "Exact statutory text"
    assert body["answer"]["retrieval_diagnostics"]["citation_validation_result"] == "passed"
    assert body["answer"]["retrieval_diagnostics"]["retrieved_references"] == diagnostics.retrieved_references


def test_chat_rejects_modified_citation_quote(client, db_session, monkeypatch):
    user = create_approved_user(db_session, email="chat-invalid-quote@medibridge.example")
    assert login_user(client, user.email).status_code == 200
    headers = _csrf_headers(client)
    conversation = client.post(
        "/api/chat/conversations",
        json={"jurisdictions": ["India"]},
        headers=headers,
    ).json()
    provision = _verified_provision()
    monkeypatch.setattr(
        chat_service,
        "retrieve_provisions",
        lambda *_args, **_kwargs: (
            [retrieval_service.RetrievedEvidence(provision, 0.02)],
            [],
            _empty_diagnostics(["India"]),
        ),
    )
    monkeypatch.setattr(
        chat_service,
        "generate_legal_answer",
        lambda **_kwargs: _generated_answer(provision, "A fabricated statutory quotation."),
    )

    response = client.post(
        f"/api/chat/conversations/{conversation['id']}/messages",
        json={"content": "What does this provision require?", "jurisdictions": ["India"]},
        headers=headers,
    )

    assert response.status_code == 201
    assert response.json()["citation_verification_status"] == "rejected"
    assert response.json()["answer"]["citations"] == []
    assert response.json()["answer"]["retrieval_diagnostics"]["citation_validation_result"] == "rejected"

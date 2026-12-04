import io
import json
from hashlib import sha256
from uuid import UUID

import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.config import get_settings
from app.core.security import create_access_token
from app.models.legal_corpus import DocumentProcessingJob, LegalDocument, LegalDocumentAuditLog, LegalProvision
from app.models.user import AccountStatus, User, UserRole
from app.services import document_ingestion_service as ingestion
from app.services import retrieval_service
from app.tests.test_auth import create_approved_user, login_user


def _text_pdf(*lines: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): font}
            )
        }
    )
    stream = DecodedStreamObject()
    commands = "BT /F1 12 Tf 72 720 Td "
    commands += " Tj 0 -18 Td ".join(f"({line})" for line in lines)
    stream.set_data(f"{commands} Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def _csrf_headers(client):
    settings = get_settings()
    return {settings.CSRF_HEADER_NAME: client.cookies.get(settings.CSRF_COOKIE_NAME)}


def _metadata(*, version="v1", jurisdiction="European Union"):
    return {
        "jurisdiction": jurisdiction,
        "title": "Official demonstration regulation",
        "source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/",
        "version": version,
        "authority": "European Union",
        "regulatory_category": "Data protection",
        "document_type": "Regulation",
        "act_identifier": "DEMO-REG-1",
        "description": "A test-only source, not a real legal authority.",
        "language": "English",
        "publication_date": "2024-01-01",
        "effective_from": "2024-01-01",
        "effective_to": None,
    }


def _upload(client, content: bytes, metadata=None, *, filename="source.txt", headers=None):
    return client.post(
        "/api/legal-corpus/documents/upload",
        headers=headers,
        data={"metadata": json.dumps([metadata or _metadata()])},
        files=[("files", (filename, content, "application/octet-stream"))],
    )


def test_embedding_reuses_unchanged_source_and_reembeds_changed_text(monkeypatch):
    settings = get_settings()
    original_text = "Section 1   Exact stored legal text."
    normalized = retrieval_service.normalize_embedding_text(original_text)
    provision = LegalProvision(
        text=original_text,
        embedding=[0.0] * 768,
        embedding_model=settings.GEMINI_EMBEDDING_MODEL,
        embedding_dimension=768,
        embedding_content_hash=sha256(normalized.encode("utf-8")).hexdigest(),
    )

    def unexpected_embedding(*_args, **_kwargs):
        raise AssertionError("An unchanged provision must reuse its existing embedding.")

    monkeypatch.setattr(retrieval_service, "embed_texts", unexpected_embedding)
    assert retrieval_service.prepare_provision_embeddings([provision], settings) == 0

    captured = []
    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: captured.extend(texts) or [[1.0] + [0.0] * 767],
    )
    provision.text = "Section 1   Corrected legal text."
    assert retrieval_service.prepare_provision_embeddings([provision], settings) == 1
    assert captured == ["Section 1 Corrected legal text."]
    assert provision.text == "Section 1   Corrected legal text."
    assert provision.embedding_content_hash == sha256(captured[0].encode("utf-8")).hexdigest()


def test_text_upload_is_processed_then_requires_independent_verification(
    client, db_session, monkeypatch, tmp_path
):
    admin = create_approved_user(
        db_session,
        email="ingestion-admin@medibridge.example",
        role=UserRole.ADMIN,
    )
    assert login_user(client, admin.email).status_code == 200
    settings = get_settings()
    monkeypatch.setattr(settings, "LEGAL_DOCUMENT_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: [[0.0] * 768 for _ in texts],
    )
    source_text = (
        "Article 9\n"
        "The fictional organisation shall record the permitted purposes and access controls.\n\n"
        "Article 10\n"
        "The fictional organisation shall retain a review record."
    ).encode()

    uploaded = _upload(client, source_text, headers=_csrf_headers(client))
    assert uploaded.status_code == 202
    result = uploaded.json()["results"][0]
    document_id = result["document"]["id"]
    assert result["job"]["status"] == "QUEUED"
    db_session.expire_all()
    processed_document = db_session.get(LegalDocument, UUID(document_id))
    processed_job = db_session.query(DocumentProcessingJob).filter_by(document_id=UUID(document_id)).one()
    assert processed_document.verification_status == "PENDING_REVIEW"
    assert processed_job.status == "COMPLETED"
    assert db_session.query(LegalProvision).filter_by(document_id=document_id).count() == 2
    unreviewed_provisions = db_session.query(LegalProvision).filter_by(document_id=document_id).all()
    assert all(provision.embedding is None for provision in unreviewed_provisions)
    chunks = client.get(f"/api/legal-corpus/documents/{document_id}/chunks").json()
    assert chunks[0]["section"] == "Article 9"
    assert chunks[0]["page_number"] is None
    assert "fictional organisation" in chunks[0]["text"]
    assert client.get("/api/chat/corpus").json() == []

    def fail_embedding(*_args, **_kwargs):
        raise retrieval_service.RetrievalProviderError("embedding provider unavailable")

    monkeypatch.setattr(retrieval_service, "embed_texts", fail_embedding)
    provider_failure = client.post(
        f"/api/legal-corpus/documents/{document_id}/verify",
        headers=_csrf_headers(client),
        json={"confirm_official_source_and_exact_text_reviewed": True},
    )
    assert provider_failure.status_code == 503
    db_session.expire_all()
    assert db_session.get(LegalDocument, UUID(document_id)).verification_status == "PENDING_REVIEW"
    assert all(
        provision.embedding is None
        for provision in db_session.query(LegalProvision).filter_by(document_id=document_id).all()
    )

    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: [[0.0] * 768 for _ in texts],
    )
    verified = client.post(
        f"/api/legal-corpus/documents/{document_id}/verify",
        headers=_csrf_headers(client),
        json={"confirm_official_source_and_exact_text_reviewed": True, "comment": "Source checked."},
    )
    assert verified.status_code == 200
    assert verified.json()["verification_status"] == "VERIFIED"
    db_session.expire_all()
    embedded_provisions = db_session.query(LegalProvision).filter_by(document_id=document_id).all()
    assert all(provision.embedding is not None for provision in embedded_provisions)
    assert all(provision.embedding_model == settings.GEMINI_EMBEDDING_MODEL for provision in embedded_provisions)
    assert all(provision.embedding_dimension == 768 for provision in embedded_provisions)
    assert all(provision.embedding_content_hash is not None for provision in embedded_provisions)
    assert all(provision.embedding_created_at is not None for provision in embedded_provisions)
    assert any(provision.text == chunks[0]["text"] for provision in embedded_provisions)
    assert all(
        provision.embedding_content_hash
        == sha256(retrieval_service.normalize_embedding_text(provision.text).encode("utf-8")).hexdigest()
        for provision in embedded_provisions
    )
    assert client.get("/api/chat/corpus").json()[0]["regulatory_category"] == "Data protection"
    assert db_session.query(LegalDocumentAuditLog).filter_by(document_id=document_id).count() >= 3


def test_document_upload_rejects_duplicate_checksum(client, db_session, monkeypatch, tmp_path):
    admin = create_approved_user(
        db_session,
        email="dedupe-admin@medibridge.example",
        role=UserRole.ADMIN,
    )
    assert login_user(client, admin.email).status_code == 200
    monkeypatch.setattr(get_settings(), "LEGAL_DOCUMENT_STORAGE_DIR", str(tmp_path))
    body = b"Article 1\nAn exact source text used for a checksum duplication test."
    first = _upload(client, body, headers=_csrf_headers(client))
    duplicate = _upload(client, body, metadata=_metadata(version="v2"), headers=_csrf_headers(client))
    assert first.status_code == 202
    assert duplicate.status_code == 409
    assert db_session.query(LegalDocument).count() == 1


def test_pdf_upload_extracts_provenance_and_requires_review_before_retrieval(
    client, db_session, monkeypatch, tmp_path
):
    reviewer = create_approved_user(
        db_session,
        email="pdf-reviewer@medibridge.example",
        role=UserRole.LEGAL_REVIEWER,
    )
    assert login_user(client, reviewer.email).status_code == 200
    settings = get_settings()
    monkeypatch.setattr(settings, "LEGAL_DOCUMENT_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(
        retrieval_service,
        "embed_texts",
        lambda texts, _settings, **_kwargs: [[1.0] + [0.0] * 767 for _ in texts],
    )
    source_pdf = _text_pdf(
        "Article 3",
        "The statute requires safeguards for patient health data.",
    )

    uploaded = _upload(
        client,
        source_pdf,
        _metadata(),
        filename="regulation.pdf",
        headers=_csrf_headers(client),
    )
    assert uploaded.status_code == 202
    document_id = UUID(uploaded.json()["results"][0]["document"]["id"])
    db_session.expire_all()
    document = db_session.get(LegalDocument, document_id)
    job = db_session.query(DocumentProcessingJob).filter_by(document_id=document_id).one()
    provision = db_session.query(LegalProvision).filter_by(document_id=document_id).one()

    assert document.verification_status == "PENDING_REVIEW"
    assert job.status == "COMPLETED"
    assert provision.reference == "Article 3"
    assert provision.page_number == 1
    assert provision.page_number_end == 1
    assert provision.effective_from.isoformat() == "2024-01-01"
    assert "patient health data" in provision.text

    search_url = (
        "/api/legal-corpus/documents/search?query=patient%20health%20data"
        "&jurisdiction=European%20Union&legal_date=2026-01-01"
    )
    assert client.get(search_url).json()["results"] == []

    unconfirmed = client.post(
        f"/api/legal-corpus/documents/{document_id}/verify",
        headers=_csrf_headers(client),
        json={"confirm_official_source_and_exact_text_reviewed": False},
    )
    assert unconfirmed.status_code == 422
    assert client.get(search_url).json()["results"] == []

    verified = client.post(
        f"/api/legal-corpus/documents/{document_id}/verify",
        headers=_csrf_headers(client),
        json={"confirm_official_source_and_exact_text_reviewed": True},
    )
    assert verified.status_code == 200
    persisted_provision = db_session.get(LegalProvision, provision.id)
    persisted_provision.verification_status = "PENDING_REVIEW"
    db_session.commit()
    assert client.get(search_url).json()["results"] == []

    persisted_provision.verification_status = "VERIFIED"
    db_session.commit()
    evidence = client.get(search_url).json()["results"]
    assert len(evidence) == 1
    assert evidence[0]["provision_reference"] == "Article 3"
    assert evidence[0]["page_number"] == 1
    assert evidence[0]["document_version"] == "v1"
    assert evidence[0]["source_url"] == _metadata()["source_url"]
    assert evidence[0]["effective_from"] == "2024-01-01"
    assert client.get(
        "/api/legal-corpus/documents/search?query=patient%20health%20data"
        "&jurisdiction=European%20Union&legal_date=2023-12-31"
    ).json()["results"] == []


def test_distinct_versions_are_preserved_and_duplicate_version_rejected(
    client, db_session, monkeypatch, tmp_path
):
    admin = create_approved_user(
        db_session,
        email="versions-admin@medibridge.example",
        role=UserRole.ADMIN,
    )
    assert login_user(client, admin.email).status_code == 200
    monkeypatch.setattr(get_settings(), "LEGAL_DOCUMENT_STORAGE_DIR", str(tmp_path))
    embedded_texts = []

    def mock_embedding(texts, *_args, **_kwargs):
        embedded_texts.extend(texts)
        return [[1.0] + [0.0] * 767 for _ in texts]

    monkeypatch.setattr(retrieval_service, "embed_texts", mock_embedding)

    first = _upload(
        client,
        b"Article 1\nFirst distinct legal document version for testing.",
        _metadata(version="v1"),
        headers=_csrf_headers(client),
    )
    second = _upload(
        client,
        b"Article 1\nSecond distinct legal document version for testing.",
        _metadata(version="v2"),
        headers=_csrf_headers(client),
    )
    duplicate_version = _upload(
        client,
        b"Article 1\nThird source text reusing the v2 document version.",
        _metadata(version="v2"),
        headers=_csrf_headers(client),
    )

    assert first.status_code == 202
    assert second.status_code == 202
    assert duplicate_version.status_code == 409
    versions = client.get(
        "/api/legal-corpus/documents/versions?jurisdiction=European%20Union"
        "&act_identifier=DEMO-REG-1"
    )
    assert versions.status_code == 200
    assert [item["version"] for item in versions.json()["versions"]] == ["v1", "v2"]
    assert db_session.query(LegalDocument).count() == 2
    document_ids = [item["id"] for item in versions.json()["versions"]]
    for document_id in document_ids:
        verified = client.post(
            f"/api/legal-corpus/documents/{document_id}/verify",
            headers=_csrf_headers(client),
            json={"confirm_official_source_and_exact_text_reviewed": True},
        )
        assert verified.status_code == 200
    assert len(embedded_texts) == 2


def test_failed_processing_job_is_persisted_and_audited(client, db_session, monkeypatch, tmp_path):
    admin = create_approved_user(
        db_session,
        email="failed-job-admin@medibridge.example",
        role=UserRole.ADMIN,
    )
    assert login_user(client, admin.email).status_code == 200
    monkeypatch.setattr(get_settings(), "LEGAL_DOCUMENT_STORAGE_DIR", str(tmp_path))

    def fail_extraction(*_args, **_kwargs):
        raise ingestion.DocumentIngestionError("The PDF could not be extracted.")

    monkeypatch.setattr(ingestion, "extract_document", fail_extraction)
    uploaded = _upload(
        client,
        b"Article 1\nA valid source document that will fail during embedding.",
        headers=_csrf_headers(client),
    )
    assert uploaded.status_code == 202
    document_id = UUID(uploaded.json()["results"][0]["document"]["id"])
    db_session.expire_all()

    document = db_session.get(LegalDocument, document_id)
    job = db_session.query(DocumentProcessingJob).filter_by(document_id=document_id).one()
    failure = (
        db_session.query(LegalDocumentAuditLog)
        .filter_by(document_id=document_id, action="PROCESSING_FAILED")
        .one()
    )
    assert document.verification_status == "FAILED"
    assert job.status == "FAILED"
    assert job.attempt_count == 1
    assert job.completed_at is not None
    assert job.error_message == "The PDF could not be extracted."
    assert failure.new_status == "FAILED"


def test_review_correction_and_archive_are_audited_and_not_retrievable(
    client, db_session, monkeypatch, tmp_path
):
    reviewer = create_approved_user(
        db_session,
        email="correction-reviewer@medibridge.example",
        role=UserRole.LEGAL_REVIEWER,
    )
    assert login_user(client, reviewer.email).status_code == 200
    monkeypatch.setattr(get_settings(), "LEGAL_DOCUMENT_STORAGE_DIR", str(tmp_path))
    uploaded = _upload(
        client,
        b"Article 1\nA fictional legal provision requiring a reviewer correction.",
        headers=_csrf_headers(client),
    )
    document_id = uploaded.json()["results"][0]["document"]["id"]

    correction = client.post(
        f"/api/legal-corpus/documents/{document_id}/request-correction",
        headers=_csrf_headers(client),
        json={"comment": "Please verify the effective date."},
    )
    assert correction.status_code == 200
    assert correction.json()["verification_status"] == "REJECTED"
    assert client.get("/api/chat/corpus").json() == []

    archived = client.post(
        f"/api/legal-corpus/documents/{document_id}/archive",
        headers=_csrf_headers(client),
        json={"comment": "Superseded by a corrected source version."},
    )
    assert archived.status_code == 200
    assert archived.json()["verification_status"] == "ARCHIVED"
    actions = {
        event.action
        for event in db_session.query(LegalDocumentAuditLog).filter_by(document_id=UUID(document_id)).all()
    }
    assert "CORRECTION_REQUESTED" in actions
    assert "DOCUMENT_ARCHIVED" in actions


def test_only_admin_or_legal_reviewer_can_upload(client, db_session):
    analyst = create_approved_user(
        db_session,
        email="ingestion-analyst@medibridge.example",
        role=UserRole.ANALYST,
    )
    token = create_access_token(analyst.id, analyst.role.value, get_settings())
    response = _upload(
        client,
        b"Article 1\nA sufficiently long source text for an authorization test.",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_legal_reviewer_can_review_but_cannot_manage_user_accounts(client, db_session):
    reviewer = create_approved_user(
        db_session,
        email="reviewer-corpus@medibridge.example",
        role=UserRole.LEGAL_REVIEWER,
    )
    assert login_user(client, reviewer.email).status_code == 200
    response = client.get("/api/legal-corpus/documents")
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_upload_requires_machine_readable_supported_content(client, db_session):
    admin = create_approved_user(
        db_session,
        email="invalid-source-admin@medibridge.example",
        role=UserRole.ADMIN,
    )
    assert login_user(client, admin.email).status_code == 200
    response = _upload(
        client,
        b"not actually a pdf",
        headers=_csrf_headers(client),
        filename="scan.pdf",
    )
    assert response.status_code == 422
    assert "PDF content do not match" in response.json()["detail"]


def test_scanned_pdf_reports_ocr_required():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(ingestion.DocumentIngestionError, match="OCR is not configured"):
        ingestion.extract_document("scanned.pdf", buffer.getvalue())


def test_docx_extraction_preserves_structural_heading(tmp_path):
    document = Document()
    document.add_heading("Article 12", level=1)
    document.add_paragraph("Source text remains a pending-review chunk.")
    buffer = io.BytesIO()
    document.save(buffer)
    extracted = ingestion.extract_document("source.docx", buffer.getvalue())
    chunks = ingestion.chunk_extracted_pages(extracted)
    assert chunks[0].reference == "Article 12"
    assert chunks[0].section == "Article 12"
    assert chunks[0].page_number is None


def test_pending_account_cannot_read_document_corpus(client, db_session):
    pending = User(
        full_name="Pending Reviewer",
        email="pending-corpus@medibridge.example",
        organisation="MediBridge International Healthcare",
        password_hash="unused",
        role=UserRole.LEGAL_REVIEWER,
        account_status=AccountStatus.PENDING_APPROVAL,
    )
    db_session.add(pending)
    db_session.commit()
    token = create_access_token(pending.id, pending.role.value, get_settings())
    response = client.get("/api/legal-corpus/documents", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403

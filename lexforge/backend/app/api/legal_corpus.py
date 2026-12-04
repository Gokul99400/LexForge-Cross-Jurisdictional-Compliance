import json
import logging
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.core.dependencies import verify_csrf_if_cookie_auth, verify_origin
from app.core.exceptions import NotFoundError
from app.core.permissions import Permission, has_permission, require_permission
from app.core.rate_limit import rate_limiter
from app.database.session import get_db
from app.models.legal_corpus import DocumentProcessingJob, LegalDocument, LegalDocumentAuditLog, LegalProvision
from app.models.user import User
from app.schemas.legal_corpus import (
    DocumentDetailResponse,
    DocumentMetadataPatch,
    DocumentProcessingJobResponse,
    DocumentRejectRequest,
    DocumentReviewRequest,
    DocumentUploadMetadata,
    DocumentUploadResponse,
    DocumentUploadResult,
    LegalDocumentListResponse,
    LegalDocumentResponse,
    LegalDocumentSubmission,
    LegalDocumentSummaryResponse,
    LegalEvidenceSearchResponse,
    LegalEvidenceSearchResult,
    LegalProvisionResponse,
    VerifyLegalDocumentRequest,
    VersionHistoryResponse,
)
from app.services.document_ingestion_service import (
    DocumentIngestionError,
    private_storage_path,
    process_document_job,
    sanitize_original_filename,
    store_private_document,
    validate_uploaded_document,
)
from app.services.retrieval_service import (
    RetrievalProviderError,
    prepare_provision_embeddings,
    retrieve_provisions,
)

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/api/legal-corpus",
    tags=["Verified Legal Corpus"],
    dependencies=[Depends(verify_origin), Depends(verify_csrf_if_cookie_auth)],
)

MANAGER_PERMISSION = Permission.REVIEW_LEGAL_EVIDENCE


def _can_review(user: User) -> bool:
    return has_permission(user.role, MANAGER_PERMISSION)


def _document_or_404(
    db: Session,
    document_id: UUID,
    current_user: User,
    *,
    with_provisions: bool = False,
) -> LegalDocument:
    query = select(LegalDocument).where(LegalDocument.id == document_id)
    if with_provisions:
        query = query.options(joinedload(LegalDocument.provisions))
    document = db.execute(query).unique().scalar_one_or_none()
    if document is None or (
        not _can_review(current_user) and document.verification_status != "VERIFIED"
    ):
        raise NotFoundError("Legal document not found.")
    return document


def _audit(
    db: Session,
    *,
    document: LegalDocument,
    actor_id: UUID | None,
    action: str,
    previous_status: str | None,
    new_status: str | None,
    comment: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        LegalDocumentAuditLog(
            document_id=document.id,
            actor_id=actor_id,
            action=action,
            previous_status=previous_status,
            new_status=new_status,
            comment=comment,
            details=details or {},
        )
    )


@router.get("/documents", response_model=LegalDocumentListResponse)
def list_documents(
    q: str | None = Query(default=None, max_length=200),
    jurisdiction: str | None = Query(default=None, pattern=r"^(India|European Union)$"),
    verification_status: str | None = Query(
        default=None,
        pattern=r"^(UPLOADED|PROCESSING|PENDING_REVIEW|VERIFIED|REJECTED|FAILED|ARCHIVED)$",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> LegalDocumentListResponse:
    base = select(LegalDocument)
    if not _can_review(current_user):
        base = base.where(LegalDocument.verification_status == "VERIFIED")
    if jurisdiction:
        base = base.where(LegalDocument.jurisdiction == jurisdiction)
    if q and q.strip():
        term = f"%{q.strip()}%"
        base = base.where(
            or_(
                LegalDocument.title.ilike(term),
                LegalDocument.act_identifier.ilike(term),
                LegalDocument.authority.ilike(term),
                LegalDocument.regulatory_category.ilike(term),
            )
        )

    base_subquery = base.subquery()
    counts = db.execute(
        select(base_subquery.c.verification_status, func.count())
        .group_by(base_subquery.c.verification_status)
    ).all()
    status_counts = {str(item[0]): int(item[1]) for item in counts}
    filtered = base
    if verification_status:
        filtered = filtered.where(LegalDocument.verification_status == verification_status)
    total = db.scalar(select(func.count()).select_from(filtered.subquery())) or 0
    documents = db.scalars(
        filtered.order_by(LegalDocument.uploaded_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    document_ids = [document.id for document in documents]
    provision_counts = {}
    if document_ids:
        provision_counts = dict(
            db.execute(
                select(LegalProvision.document_id, func.count())
                .where(LegalProvision.document_id.in_(document_ids))
                .group_by(LegalProvision.document_id)
            ).all()
        )
    items = []
    for document in documents:
        items.append(
            LegalDocumentSummaryResponse(
                id=document.id,
                jurisdiction=document.jurisdiction,
                title=document.title,
                source_url=document.source_url,
                version=document.version,
                effective_from=document.effective_from,
                effective_to=document.effective_to,
                description=document.description,
                authority=document.authority,
                regulatory_category=document.regulatory_category,
                document_type=document.document_type,
                act_identifier=document.act_identifier,
                publication_date=document.publication_date,
                language=document.language,
                verification_status=document.verification_status,
                original_filename=document.original_filename,
                file_size_bytes=document.file_size_bytes,
                uploaded_at=document.uploaded_at,
                verified_at=document.verified_at,
                provisions_count=provision_counts.get(document.id, 0),
            )
        )
    return LegalDocumentListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        status_counts=status_counts,
    )


@router.post("/documents", response_model=LegalDocumentResponse, status_code=status.HTTP_201_CREATED)
def submit_document(
    payload: LegalDocumentSubmission,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.MANAGE_LEGAL_CORPUS)),
) -> LegalDocument:
    if any(item.effective_from and item.effective_from < payload.effective_from for item in payload.provisions):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A provision cannot become effective before its document version.",
        )
    document = LegalDocument(
        jurisdiction=payload.jurisdiction,
        title=payload.title.strip(),
        source_url=str(payload.source_url),
        version=payload.version.strip(),
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        verification_status="PENDING_REVIEW",
        provisions=[
            LegalProvision(
                reference=item.reference,
                section=item.reference,
                text=item.text,
                effective_from=item.effective_from,
                effective_to=item.effective_to,
                verification_status="PENDING_REVIEW",
            )
            for item in payload.provisions
        ],
    )
    db.add(document)
    db.flush()
    _audit(
        db,
        document=document,
        actor_id=current_user.id,
        action="MANUAL_PROVISION_SUBMITTED",
        previous_status=None,
        new_status="PENDING_REVIEW",
        details={"provision_count": len(payload.provisions)},
    )
    db.commit()
    db.refresh(document)
    return document


@router.post("/documents/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    metadata: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.MANAGE_LEGAL_CORPUS)),
    settings: Settings = Depends(get_settings),
) -> DocumentUploadResponse:
    rate_limiter.check(
        f"legal-document-upload:{current_user.id}",
        settings.DOCUMENT_UPLOAD_RATE_LIMIT_MAX_REQUESTS,
        settings.DOCUMENT_UPLOAD_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not files:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Select at least one source file.")
    if len(files) > settings.LEGAL_DOCUMENT_MAX_BATCH_FILES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Upload no more than {settings.LEGAL_DOCUMENT_MAX_BATCH_FILES} files per request.",
        )
    try:
        raw_metadata = json.loads(metadata)
        metadata_items = TypeAdapter(list[DocumentUploadMetadata]).validate_python(raw_metadata)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Document metadata is invalid.") from exc
    if len(metadata_items) != len(files):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide one metadata record for each uploaded file.",
        )

    prepared = []
    checksums: set[str] = set()
    total_bytes = 0
    for upload, metadata_item in zip(files, metadata_items, strict=True):
        filename = sanitize_original_filename(upload.filename or "")
        content = await upload.read(settings.LEGAL_DOCUMENT_MAX_BYTES + 1)
        total_bytes += len(content)
        if total_bytes > settings.LEGAL_DOCUMENT_MAX_BATCH_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="The combined upload size exceeds the configured batch limit.",
            )
        try:
            media_type, checksum = validate_uploaded_document(filename, content, settings)
        except DocumentIngestionError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        if checksum in checksums or db.scalar(
            select(LegalDocument.id).where(LegalDocument.file_sha256 == checksum)
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A document with the same source-file checksum already exists: {filename}.",
            )
        checksums.add(checksum)
        prepared.append((filename, content, media_type, checksum, metadata_item))

    documents: list[LegalDocument] = []
    jobs: list[DocumentProcessingJob] = []
    stored_paths: list[Path] = []
    try:
        for filename, content, media_type, checksum, item in prepared:
            storage_key = f"{uuid4().hex}{Path(filename).suffix.lower()}"
            path = store_private_document(settings, storage_key, content)
            stored_paths.append(path)
            document = LegalDocument(
                jurisdiction=item.jurisdiction,
                title=item.title,
                source_url=str(item.source_url),
                version=item.version,
                effective_from=item.effective_from,
                effective_to=item.effective_to,
                description=item.description,
                authority=item.authority,
                regulatory_category=item.regulatory_category,
                document_type=item.document_type,
                act_identifier=item.act_identifier,
                publication_date=item.publication_date,
                language=item.language,
                verification_status="UPLOADED",
                uploaded_by=current_user.id,
                file_sha256=checksum,
                storage_key=storage_key,
                original_filename=filename,
                file_media_type=media_type,
                file_size_bytes=len(content),
            )
            db.add(document)
            db.flush()
            job = DocumentProcessingJob(document_id=document.id, created_by=current_user.id, status="QUEUED")
            db.add(job)
            db.flush()
            _audit(
                db,
                document=document,
                actor_id=current_user.id,
                action="DOCUMENT_UPLOADED",
                previous_status=None,
                new_status="UPLOADED",
                details={"job_id": str(job.id), "sha256": checksum},
            )
            documents.append(document)
            jobs.append(job)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        for path in stored_paths:
            path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The document version or source file already exists.",
        ) from exc
    except Exception:
        db.rollback()
        for path in stored_paths:
            path.unlink(missing_ok=True)
        raise

    results = []
    for document, job in zip(documents, jobs, strict=True):
        db.refresh(document)
        db.refresh(job)
        results.append(
            DocumentUploadResult(
                document=LegalDocumentResponse.model_validate(document),
                job=DocumentProcessingJobResponse.model_validate(job),
            )
        )
        background_tasks.add_task(process_document_job, job.id, settings)
    return DocumentUploadResponse(results=results)


@router.get("/documents/search", response_model=LegalEvidenceSearchResponse)
def search_verified_evidence(
    query: str = Query(min_length=1, max_length=1000),
    jurisdiction: str = Query(pattern=r"^(India|European Union)$"),
    legal_date: date | None = None,
    regulatory_category: str | None = Query(default=None, max_length=100),
    document_version: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
    settings: Settings = Depends(get_settings),
) -> LegalEvidenceSearchResponse:
    applicable_date = legal_date or date.today()
    try:
        retrieved, _, _diagnostics = retrieve_provisions(
            db,
            query,
            recent_user_messages=[],
            jurisdictions=[jurisdiction],
            legal_date=applicable_date,
            document_id=None,
            document_version=document_version,
            regulatory_category=regulatory_category,
            settings=settings,
            top_k=20,
        )
    except RetrievalProviderError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    results = [
        LegalEvidenceSearchResult(
            provision_id=item.provision.id,
            jurisdiction=item.provision.document.jurisdiction,
            document_name=item.provision.document.title,
            authority=item.provision.document.authority,
            regulatory_category=item.provision.document.regulatory_category,
            act_identifier=item.provision.document.act_identifier,
            document_type=item.provision.document.document_type,
            provision_reference=item.provision.reference,
            exact_text=item.provision.text,
            source_url=item.provision.document.source_url,
            document_version=item.provision.document.version,
            effective_from=item.provision.effective_from or item.provision.document.effective_from,
            effective_to=item.provision.effective_to or item.provision.document.effective_to,
            page_number=item.provision.page_number,
            page_number_end=item.provision.page_number_end,
            score=item.score,
        )
        for item in retrieved
    ]
    return LegalEvidenceSearchResponse(query=query, legal_date=applicable_date, results=results)


@router.get("/documents/versions", response_model=VersionHistoryResponse)
def get_version_history(
    jurisdiction: str = Query(pattern=r"^(India|European Union)$"),
    act_identifier: str = Query(min_length=1, max_length=160),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> VersionHistoryResponse:
    query = select(LegalDocument).where(
        LegalDocument.jurisdiction == jurisdiction,
        LegalDocument.act_identifier == act_identifier,
    )
    if not _can_review(current_user):
        query = query.where(LegalDocument.verification_status == "VERIFIED")
    versions = db.scalars(query.order_by(LegalDocument.publication_date, LegalDocument.version)).all()
    if not versions:
        raise NotFoundError("No accessible versions were found for this legal document.")
    return VersionHistoryResponse(act_identifier=act_identifier, versions=versions)


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> DocumentDetailResponse:
    document = _document_or_404(db, document_id, current_user, with_provisions=True)
    if not _can_review(current_user):
        return DocumentDetailResponse(document=document, jobs=[], audit_events=[])
    jobs = db.scalars(
        select(DocumentProcessingJob)
        .where(DocumentProcessingJob.document_id == document.id)
        .order_by(DocumentProcessingJob.created_at.desc())
    ).all()
    audit_events = db.scalars(
        select(LegalDocumentAuditLog)
        .where(LegalDocumentAuditLog.document_id == document.id)
        .order_by(LegalDocumentAuditLog.created_at.desc())
    ).all()
    return DocumentDetailResponse(document=document, jobs=jobs, audit_events=audit_events)


@router.get("/documents/{document_id}/chunks", response_model=list[LegalProvisionResponse])
def get_document_chunks(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> list[LegalProvision]:
    _document_or_404(db, document_id, current_user)
    return list(
        db.scalars(
            select(LegalProvision)
            .where(LegalProvision.document_id == document_id)
            .order_by(LegalProvision.chunk_index, LegalProvision.reference)
        ).all()
    )


@router.get("/documents/{document_id}/text", response_class=PlainTextResponse)
def get_extracted_document_text(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.USE_LEGAL_ASSISTANT)),
) -> PlainTextResponse:
    document = _document_or_404(db, document_id, current_user)
    provisions = db.scalars(
        select(LegalProvision)
        .where(LegalProvision.document_id == document.id)
        .order_by(LegalProvision.chunk_index, LegalProvision.reference)
    ).all()
    text = "\n\n".join(f"{item.reference}\n{item.text}" for item in provisions)
    return PlainTextResponse(content=text, headers={"Cache-Control": "no-store"})


@router.get("/documents/{document_id}/download")
def download_source_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.REVIEW_LEGAL_EVIDENCE)),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    document = _document_or_404(db, document_id, current_user)
    if not document.storage_key or not document.original_filename:
        raise NotFoundError("The original uploaded source file is unavailable.")
    try:
        path = private_storage_path(settings, document.storage_key)
    except DocumentIngestionError as exc:
        logger.error("Invalid private storage key for legal document %s.", document.id)
        raise NotFoundError("The original uploaded source file is unavailable.") from exc
    if not path.is_file():
        raise NotFoundError("The original uploaded source file is unavailable.")
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=sanitize_original_filename(document.original_filename),
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/documents/{document_id}/verify", response_model=LegalDocumentResponse)
def verify_document(
    document_id: UUID,
    payload: VerifyLegalDocumentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.REVIEW_LEGAL_EVIDENCE)),
    settings: Settings = Depends(get_settings),
) -> LegalDocument:
    document = _document_or_404(db, document_id, current_user, with_provisions=True)
    if document.verification_status != "PENDING_REVIEW":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only documents pending review can be verified.")
    if not document.provisions:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A document without provisions cannot be verified.")

    try:
        prepare_provision_embeddings(document.provisions, settings)
    except RetrievalProviderError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    previous_status = document.verification_status
    document.verification_status = "VERIFIED"
    document.verified_by = current_user.id
    document.verified_at = now
    for provision in document.provisions:
        provision.verification_status = "VERIFIED"
        provision.verified_by = current_user.id
        provision.verified_at = now
    _audit(
        db,
        document=document,
        actor_id=current_user.id,
        action="DOCUMENT_VERIFIED",
        previous_status=previous_status,
        new_status="VERIFIED",
        comment=payload.comment,
    )
    db.commit()
    db.refresh(document)
    return document


@router.post("/documents/{document_id}/reject", response_model=LegalDocumentResponse)
def reject_document(
    document_id: UUID,
    payload: DocumentRejectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.REVIEW_LEGAL_EVIDENCE)),
) -> LegalDocument:
    return _set_review_status(
        document_id,
        db,
        current_user,
        action="DOCUMENT_REJECTED",
        comment=payload.comment,
    )


@router.post("/documents/{document_id}/request-correction", response_model=LegalDocumentResponse)
def request_document_correction(
    document_id: UUID,
    payload: DocumentRejectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.REVIEW_LEGAL_EVIDENCE)),
) -> LegalDocument:
    return _set_review_status(
        document_id,
        db,
        current_user,
        action="CORRECTION_REQUESTED",
        comment=payload.comment,
    )


def _set_review_status(
    document_id: UUID,
    db: Session,
    current_user: User,
    *,
    action: str,
    comment: str,
) -> LegalDocument:
    document = _document_or_404(db, document_id, current_user, with_provisions=True)
    if document.verification_status != "PENDING_REVIEW":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only documents pending review can be rejected.")
    previous_status = document.verification_status
    document.verification_status = "REJECTED"
    for provision in document.provisions:
        provision.verification_status = "REJECTED"
    _audit(
        db,
        document=document,
        actor_id=current_user.id,
        action=action,
        previous_status=previous_status,
        new_status="REJECTED",
        comment=comment,
    )
    db.commit()
    db.refresh(document)
    return document


@router.post("/documents/{document_id}/reprocess", response_model=DocumentUploadResult, status_code=status.HTTP_202_ACCEPTED)
def reprocess_document(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.MANAGE_LEGAL_CORPUS)),
    settings: Settings = Depends(get_settings),
) -> DocumentUploadResult:
    document = _document_or_404(db, document_id, current_user, with_provisions=True)
    if document.verification_status not in {"FAILED", "UPLOADED"} or document.provisions:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only failed or unprocessed documents without extracted provisions can be reprocessed.",
        )
    previous_status = document.verification_status
    document.verification_status = "UPLOADED"
    job = DocumentProcessingJob(document_id=document.id, created_by=current_user.id, status="QUEUED")
    db.add(job)
    db.flush()
    _audit(
        db,
        document=document,
        actor_id=current_user.id,
        action="PROCESSING_RETRY_QUEUED",
        previous_status=previous_status,
        new_status="UPLOADED",
        details={"job_id": str(job.id)},
    )
    db.commit()
    db.refresh(document)
    db.refresh(job)
    background_tasks.add_task(process_document_job, job.id, settings)
    return DocumentUploadResult(document=document, job=job)


@router.post("/documents/{document_id}/archive", response_model=LegalDocumentResponse)
def archive_document(
    document_id: UUID,
    payload: DocumentReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.REVIEW_LEGAL_EVIDENCE)),
) -> LegalDocument:
    document = _document_or_404(db, document_id, current_user, with_provisions=True)
    if document.verification_status == "ARCHIVED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This document is already archived.")
    previous_status = document.verification_status
    document.verification_status = "ARCHIVED"
    for provision in document.provisions:
        provision.verification_status = "ARCHIVED"
    _audit(
        db,
        document=document,
        actor_id=current_user.id,
        action="DOCUMENT_ARCHIVED",
        previous_status=previous_status,
        new_status="ARCHIVED",
        comment=payload.comment,
    )
    db.commit()
    db.refresh(document)
    return document


@router.patch("/documents/{document_id}", response_model=LegalDocumentResponse)
def update_document_metadata(
    document_id: UUID,
    payload: DocumentMetadataPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.MANAGE_LEGAL_CORPUS)),
) -> LegalDocument:
    document = _document_or_404(db, document_id, current_user, with_provisions=True)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Provide at least one metadata field.")
    if document.verification_status == "ARCHIVED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Archived document metadata is immutable.")
    previous_status = document.verification_status
    before_values = {
        field: getattr(document, field).isoformat()
        if hasattr(getattr(document, field), "isoformat")
        else getattr(document, field)
        for field in changes
    }
    for field, value in changes.items():
        setattr(document, field, str(value) if field == "source_url" and value is not None else value)
    document.verification_status = "PENDING_REVIEW"
    document.verified_by = None
    document.verified_at = None
    for provision in document.provisions:
        if provision.chunk_index is not None:
            provision.effective_from = document.effective_from
            provision.effective_to = document.effective_to
        provision.verification_status = "PENDING_REVIEW"
        provision.verified_by = None
        provision.verified_at = None
    _audit(
        db,
        document=document,
        actor_id=current_user.id,
        action="METADATA_UPDATED",
        previous_status=previous_status,
        new_status="PENDING_REVIEW",
        details={
            "fields": sorted(changes),
            "before": before_values,
            "after": {
                field: value.isoformat() if hasattr(value, "isoformat") else str(value) if field == "source_url" else value
                for field, value in changes.items()
            },
        },
    )
    db.commit()
    db.refresh(document)
    return document


@router.get("/documents/{document_id}/jobs", response_model=list[DocumentProcessingJobResponse])
def get_processing_jobs(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.REVIEW_LEGAL_EVIDENCE)),
) -> list[DocumentProcessingJob]:
    _document_or_404(db, document_id, current_user)
    return list(
        db.scalars(
            select(DocumentProcessingJob)
            .where(DocumentProcessingJob.document_id == document_id)
            .order_by(DocumentProcessingJob.created_at.desc())
        ).all()
    )

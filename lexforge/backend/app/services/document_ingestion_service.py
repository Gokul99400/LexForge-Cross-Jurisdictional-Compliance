import hashlib
import io
import logging
import os
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from bs4 import BeautifulSoup
from docx import Document
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.config import Settings
from app.models.legal_corpus import DocumentProcessingJob, LegalDocumentAuditLog, LegalProvision

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".html", ".htm"}
MAX_PDF_PAGES = 2000
MAX_EXTRACTED_CHARACTERS = 5_000_000
MAX_CHUNK_CHARACTERS = 3500
HEADING_PATTERN = re.compile(
    r"^\s*(?:(?:chapter|part|section|article|art\.?|rule|schedule|annex(?:e|ure)?)\s+"
    r"[\w()./-]+.*|(?:第\s*\d+\s*(?:条|条款)).*)$",
    re.IGNORECASE,
)


class DocumentIngestionError(ValueError):
    pass


@dataclass(frozen=True)
class ExtractedPage:
    number: int | None
    text: str


@dataclass(frozen=True)
class ExtractedChunk:
    index: int
    reference: str
    section: str | None
    text: str
    page_number: int | None
    page_number_end: int | None


def sanitize_original_filename(filename: str) -> str:
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    safe = "".join(character for character in basename if character.isprintable() and character not in '<>:"|?*')
    safe = safe.strip().strip(".")
    if not safe:
        raise DocumentIngestionError("The uploaded file must have a valid filename.")
    return safe[:255]


def validate_uploaded_document(filename: str, content: bytes, settings: Settings) -> tuple[str, str]:
    if not content:
        raise DocumentIngestionError("The uploaded file is empty.")
    if len(content) > settings.LEGAL_DOCUMENT_MAX_BYTES:
        raise DocumentIngestionError(
            f"The uploaded file exceeds the {settings.LEGAL_DOCUMENT_MAX_BYTES // (1024 * 1024)} MB size limit."
        )

    extension = Path(sanitize_original_filename(filename)).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise DocumentIngestionError("Supported file formats are PDF, DOCX, TXT, and HTML.")
    media_types = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".txt": "text/plain",
        ".html": "text/html",
        ".htm": "text/html",
    }

    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise DocumentIngestionError("The file extension and PDF content do not match.")
    if extension == ".docx":
        _validate_docx_archive(content)
    if extension in {".txt", ".html", ".htm"}:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DocumentIngestionError("Text and HTML uploads must use UTF-8 encoding.") from exc

    return media_types[extension], hashlib.sha256(content).hexdigest()


def _validate_docx_archive(content: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
            expanded_size = sum(item.file_size for item in archive.infolist())
            if (
                "word/document.xml" not in names
                or len(names) > 2000
                or expanded_size > 50 * 1024 * 1024
            ):
                raise DocumentIngestionError("The DOCX file is invalid or exceeds the safe extraction limit.")
    except zipfile.BadZipFile as exc:
        raise DocumentIngestionError("The uploaded DOCX file is invalid.") from exc


def private_storage_root(settings: Settings) -> Path:
    configured = Path(settings.LEGAL_DOCUMENT_STORAGE_DIR).expanduser()
    if not configured.is_absolute():
        configured = Path(__file__).resolve().parents[2] / configured
    root = configured.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name != "nt":
        root.chmod(0o700)
    return root


def store_private_document(settings: Settings, storage_key: str, content: bytes) -> Path:
    path = private_storage_path(settings, storage_key)
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as file_handle:
            file_handle.write(content)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return path


def private_storage_path(settings: Settings, storage_key: str) -> Path:
    if Path(storage_key).name != storage_key:
        raise DocumentIngestionError("The stored file reference is invalid.")
    root = private_storage_root(settings)
    target = (root / storage_key).resolve()
    if target.parent != root:
        raise DocumentIngestionError("The stored file reference is invalid.")
    return target


def extract_document(filename: str, content: bytes) -> list[ExtractedPage]:
    extension = Path(sanitize_original_filename(filename)).suffix.lower()
    try:
        if extension == ".pdf":
            reader = PdfReader(io.BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise DocumentIngestionError("Encrypted PDFs are not supported; upload an accessible source file.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise DocumentIngestionError(f"PDFs are limited to {MAX_PDF_PAGES} pages.")
            pages = [
                ExtractedPage(number=index, text=(page.extract_text() or ""))
                for index, page in enumerate(reader.pages, start=1)
            ]
        elif extension == ".docx":
            _validate_docx_archive(content)
            document = Document(io.BytesIO(content))
            paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
            table_rows = [
                " | ".join(cell.text.strip() for cell in row.cells)
                for table in document.tables
                for row in table.rows
            ]
            pages = [ExtractedPage(number=None, text="\n".join(paragraphs + table_rows))]
        elif extension == ".html" or extension == ".htm":
            soup = BeautifulSoup(content.decode("utf-8-sig"), "html.parser")
            for element in soup(["script", "style", "noscript", "svg", "iframe", "nav", "footer", "form"]):
                element.decompose()
            pages = [ExtractedPage(number=None, text=soup.get_text("\n"))]
        elif extension == ".txt":
            pages = [ExtractedPage(number=None, text=content.decode("utf-8-sig"))]
        else:
            raise DocumentIngestionError("Unsupported document format.")
    except DocumentIngestionError:
        raise
    except Exception as exc:
        logger.info("Document extraction failed; extension=%s error_type=%s.", extension, type(exc).__name__)
        raise DocumentIngestionError("The file could not be safely extracted. Verify its format and try again.") from exc

    pages = [
        ExtractedPage(
            number=page.number,
            text="\n".join(line.rstrip() for line in page.text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n").splitlines()).strip(),
        )
        for page in pages
    ]
    if sum(len(page.text) for page in pages) > MAX_EXTRACTED_CHARACTERS:
        raise DocumentIngestionError("The extracted text exceeds the safe processing limit.")
    if not any(page.text.strip() for page in pages):
        if extension == ".pdf":
            raise DocumentIngestionError(
                "No machine-readable text was found in this PDF. OCR is not configured; provide a text-based official source."
            )
        raise DocumentIngestionError("The document contains no readable text.")
    return pages


def chunk_extracted_pages(pages: list[ExtractedPage]) -> list[ExtractedChunk]:
    chunks: list[ExtractedChunk] = []
    current_lines: list[str] = []
    current_pages: list[int] = []
    current_characters = 0
    active_section: str | None = None
    section_chunk_count: dict[str, int] = {}

    def flush() -> None:
        nonlocal current_lines, current_pages, current_characters
        text = "\n".join(current_lines).strip()
        if not text:
            current_lines = []
            current_pages = []
            current_characters = 0
            return
        section_number = section_chunk_count.get(active_section or "", 0) + 1
        section_chunk_count[active_section or ""] = section_number
        if active_section:
            reference = active_section if section_number == 1 else f"{active_section} (continued {section_number})"
        else:
            reference = f"Unlabelled source text (chunk {len(chunks) + 1})"
        chunks.append(
            ExtractedChunk(
                index=len(chunks),
                reference=reference[:160],
                section=active_section,
                text=text,
                page_number=min(current_pages) if current_pages else None,
                page_number_end=max(current_pages) if current_pages else None,
            )
        )
        current_lines = []
        current_pages = []
        current_characters = 0

    def split_long_line(line: str) -> list[str]:
        segments = []
        start = 0
        while start < len(line):
            end = min(start + MAX_CHUNK_CHARACTERS, len(line))
            if end < len(line):
                boundary = line.rfind(" ", start, end)
                if boundary > start:
                    end = boundary + 1
            segments.append(line[start:end])
            start = end
        return segments

    for page in pages:
        for line in page.text.splitlines():
            cleaned = line.strip()
            if not cleaned:
                if current_lines and current_lines[-1] != "":
                    current_lines.append("")
                    current_characters += 1
                continue
            if HEADING_PATTERN.match(cleaned):
                flush()
                active_section = cleaned
            for segment in split_long_line(cleaned):
                if current_characters + len(segment) + 1 > MAX_CHUNK_CHARACTERS:
                    flush()
                current_lines.append(segment)
                current_characters += len(segment) + 1
                if page.number is not None:
                    current_pages.append(page.number)
    flush()
    return chunks


def _mark_job_failed(job_id: UUID, message: str) -> None:
    from app.database.session import SessionLocal

    with SessionLocal() as db:
        job = db.scalar(
            select(DocumentProcessingJob)
            .options(joinedload(DocumentProcessingJob.document))
            .where(DocumentProcessingJob.id == job_id)
        )
        if job is None:
            logger.error("Unable to mark missing document processing job %s as failed.", job_id)
            return
        job.status = "FAILED"
        job.error_message = message
        job.completed_at = datetime.now(timezone.utc)
        job.document.verification_status = "FAILED"
        db.add(
            LegalDocumentAuditLog(
                document_id=job.document_id,
                action="PROCESSING_FAILED",
                previous_status="PROCESSING",
                new_status="FAILED",
                comment=message,
                details={"job_id": str(job.id)},
            )
        )
        db.commit()


def process_document_job(job_id: UUID, settings: Settings) -> None:
    from app.database.session import SessionLocal

    with SessionLocal() as db:
        job = db.scalar(
            select(DocumentProcessingJob)
            .options(joinedload(DocumentProcessingJob.document))
            .where(DocumentProcessingJob.id == job_id)
            .with_for_update(of=DocumentProcessingJob)
        )
        if job is None:
            logger.error("Document processing job %s was not found.", job_id)
            return
        if job.status in {"PROCESSING", "COMPLETED"}:
            return
        document = job.document
        job.status = "PROCESSING"
        job.attempt_count += 1
        job.started_at = datetime.now(timezone.utc)
        job.error_message = None
        previous_status = document.verification_status
        document.verification_status = "PROCESSING"
        db.add(
            LegalDocumentAuditLog(
                document_id=document.id,
                action="PROCESSING_STARTED",
                previous_status=previous_status,
                new_status="PROCESSING",
                details={"job_id": str(job.id), "attempt": job.attempt_count},
            )
        )
        db.commit()
        storage_key = document.storage_key
        filename = document.original_filename

    try:
        if not storage_key or not filename:
            raise DocumentIngestionError("The private source file reference is missing.")
        file_path = private_storage_path(settings, storage_key)
        content = file_path.read_bytes()
        media_type, checksum = validate_uploaded_document(filename, content, settings)
        if checksum != document.file_sha256:
            raise DocumentIngestionError("The stored source file checksum does not match the uploaded document.")
        pages = extract_document(filename, content)
        chunks = chunk_extracted_pages(pages)
        if not chunks:
            raise DocumentIngestionError("No legally reviewable text chunks could be extracted.")

        with SessionLocal() as db:
            job = db.scalar(
                select(DocumentProcessingJob)
                .options(joinedload(DocumentProcessingJob.document))
                .where(DocumentProcessingJob.id == job_id)
            )
            if job is None:
                raise DocumentIngestionError("The processing job was removed before completion.")
            document = job.document
            for chunk in chunks:
                db.add(
                    LegalProvision(
                        document_id=document.id,
                        reference=chunk.reference,
                        section=chunk.section,
                        text=chunk.text,
                        page_number=chunk.page_number,
                        page_number_end=chunk.page_number_end,
                        chunk_index=chunk.index,
                        effective_from=document.effective_from,
                        effective_to=document.effective_to,
                        verification_status="PENDING_REVIEW",
                    )
                )
            job.status = "COMPLETED"
            job.completed_at = datetime.now(timezone.utc)
            document.file_media_type = media_type
            document.verification_status = "PENDING_REVIEW"
            db.add(
                LegalDocumentAuditLog(
                    document_id=document.id,
                    action="PROCESSING_COMPLETED",
                    previous_status="PROCESSING",
                    new_status="PENDING_REVIEW",
                    details={"job_id": str(job.id), "chunk_count": len(chunks)},
                )
            )
            db.commit()
    except DocumentIngestionError as exc:
        _mark_job_failed(job_id, str(exc))
    except Exception as exc:
        _mark_job_failed(job_id, "Document processing failed unexpectedly; retry or contact an administrator.")
        logger.error(
            "Unexpected legal-document processing failure; job_id=%s error_type=%s.",
            job_id,
            type(exc).__name__,
        )

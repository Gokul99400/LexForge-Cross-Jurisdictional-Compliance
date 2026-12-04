# LexForge — Cross-Jurisdictional Regulatory Conflict Resolver (MediBridge Healthcare Edition)

LexForge combines a React + TypeScript + Vite + Tailwind frontend with a FastAPI/PostgreSQL backend. The AI Legal Assistant is a private, evidence-grounded chat experience for India and the European Union.

## Run
    npm install
    npm run dev      # http://localhost:5173
    npm run build    # type-check + production build

For Vercel + Render staging deployment, production environment templates, persistent document storage, and release commands, see [DEPLOYMENT.md](./DEPLOYMENT.md).

## Structure
- src/data/ — mock data (fictional, no fabricated statutory text)
- src/services/ — API clients and feature services
- src/components/ — layout, common and per-feature components
- src/pages/ — protected application pages, including the AI Legal Assistant
- backend/app/ — authenticated APIs, PostgreSQL models, hybrid RAG retrieval, Gemini integration and citation validation

## AI Legal Assistant
Start the PostgreSQL service with pgvector and apply the database migrations:

    cd backend
    docker compose pull postgres
    docker compose up -d
    python -m pip install -r requirements.txt
    python -m alembic upgrade head

Configure `DATABASE_URL`, `JWT_SECRET_KEY`, and `GEMINI_API_KEY` in the backend environment, then run:

    uvicorn app.main:app --reload

The assistant uses PostgreSQL full-text search plus pgvector semantic search. The Admin/Legal Reviewer document dashboard is available at `/admin/documents`; analysts can browse verified corpus records at `/legal-corpus`. Upload official PDF, DOCX, TXT, or HTML sources (20 MB per file by default) with the issuing authority, framework category, document type, Act/instrument identifier, version, official source URL, and effective dates. Source files are stored under the backend's private `LEGAL_DOCUMENT_STORAGE_DIR` (default `backend/private_documents/`, excluded from Git); they are never served as static assets.

Uploads use `POST /api/legal-corpus/documents/upload`, are checksum-deduplicated, and enter the `UPLOADED -> PROCESSING -> PENDING_REVIEW` lifecycle. The default limits are 20 MB per file, 10 files, and 100 MB combined per request. The backend extracts machine-readable text and records section/chunk and PDF page provenance. It does not generate embeddings for pending evidence: embeddings are generated server-side only as part of the reviewer's verification action. Embedding input is normalized separately; the original statutory text is preserved for quotations and citation checks. The stored embedding metadata includes model, dimension, normalized-text SHA-256, and creation time; unchanged embeddings are reused. Scanned PDFs with no text layer fail with an explicit OCR-required status; OCR is not configured. Reviewers can inspect extracted chunks, download the private original, inspect processing/review history, verify, reject, request a correction, archive, or retry eligible failed jobs. Verification requires an explicit reviewer confirmation of the official source and exact text. Only `VERIFIED` documents and provisions effective on the selected date are eligible for retrieval. Changes to substantive metadata return a verified version to pending review. Versions and audit history are retained rather than overwritten or deleted.

Retrieval combines PostgreSQL `websearch_to_tsquery` keyword search and pgvector cosine similarity using configurable weighted reciprocal-rank fusion. Settings include `RAG_TOP_K`, `RAG_CANDIDATE_LIMIT`, `RAG_RRF_K`, `RAG_KEYWORD_WEIGHT`, `RAG_VECTOR_WEIGHT`, and `RAG_MIN_COSINE_SIMILARITY`. The assistant's developer diagnostics show the applied filters, candidate/result counts, date exclusions, selected source references, retrieval duration, and deterministic citation-validation status. Retrieval settings and diagnostics are persisted with each assistant response; no API credentials are included.

For an existing, approved, email-verified account to become the primary Admin when no primary Admin currently exists, run this explicit recovery operation from `backend`:

    python -m app.cli promote-admin --email existing-account@example.org --confirm

The CLI also requires typing the exact account email. It preserves the account and password hash, rejects an existing primary Admin or unapproved/unverified account, and writes an approval audit event. The migration enforces at most one primary Admin. Apply migrations with `python -m alembic upgrade head`; the Stage 4 migration is intentionally non-destructive and must be changed through forward migrations.

The text-provision API `/api/legal-corpus/documents` remains available for controlled corpus entry. It also creates pending-review evidence and does not bypass reviewer verification. The initial database intentionally contains no invented or placeholder statutes; until verified corpus content is ingested, the assistant returns its explicit insufficient-evidence response. Synthetic provisions and mock embeddings are used only in automated tests; a real MediBridge legal answer requires actual approved source documents and a configured Gemini API key.

Gemini is called only by the backend. Do not put its API key in frontend variables. Never enter real patient records or sensitive identifiers in hackathon demonstrations; input checks reject common direct identifiers, but are not a substitute for keeping sensitive data out of demo environments.

## Limitations (by design)
- Legal provisions must be ingested from authoritative sources and independently verified; other illustrative feature-analysis data is never used as RAG evidence.
- The assistant validates citation IDs, exact quotations, jurisdiction, corpus version and effective dates deterministically. Interpretations still require human legal review.
- Output is preliminary compliance-engineering analysis, not legal advice.

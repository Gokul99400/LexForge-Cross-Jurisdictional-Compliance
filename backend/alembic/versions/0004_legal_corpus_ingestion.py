"""Add secure legal document ingestion, review history, and provenance.

Revision ID: 0004_legal_corpus_ingestion
Revises: 0003_legal_assistant_rag
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_legal_corpus_ingestion"
down_revision: Union[str, None] = "0003_legal_assistant_rag"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    primary_admin_count = connection.execute(
        sa.text("SELECT count(*) FROM users WHERE is_primary_admin = true")
    ).scalar_one()
    if primary_admin_count > 1:
        raise RuntimeError(
            "Cannot add the primary Admin uniqueness guard: multiple primary Admins already exist. "
            "Resolve that condition explicitly before retrying this migration."
        )

    op.add_column(
        "chat_conversations",
        sa.Column("regulatory_category", sa.String(length=100), nullable=True),
    )
    op.add_column("legal_documents", sa.Column("description", sa.Text(), nullable=False, server_default=""))
    op.add_column("legal_documents", sa.Column("authority", sa.String(length=200), nullable=False, server_default=""))
    op.add_column(
        "legal_documents", sa.Column("regulatory_category", sa.String(length=100), nullable=False, server_default="")
    )
    op.add_column("legal_documents", sa.Column("document_type", sa.String(length=80), nullable=False, server_default=""))
    op.add_column("legal_documents", sa.Column("act_identifier", sa.String(length=160), nullable=True))
    op.add_column("legal_documents", sa.Column("publication_date", sa.Date(), nullable=True))
    op.add_column(
        "legal_documents", sa.Column("language", sa.String(length=40), nullable=False, server_default="English")
    )
    op.add_column("legal_documents", sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column(
        "legal_documents",
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.add_column("legal_documents", sa.Column("file_sha256", sa.String(length=64), nullable=True))
    op.add_column("legal_documents", sa.Column("storage_key", sa.String(length=255), nullable=True))
    op.add_column("legal_documents", sa.Column("original_filename", sa.String(length=255), nullable=True))
    op.add_column("legal_documents", sa.Column("file_media_type", sa.String(length=120), nullable=True))
    op.add_column("legal_documents", sa.Column("file_size_bytes", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_legal_documents_uploaded_by_users",
        "legal_documents",
        "users",
        ["uploaded_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_legal_documents_authority", "legal_documents", ["authority"])
    op.create_index("ix_legal_documents_category", "legal_documents", ["regulatory_category"])
    op.create_unique_constraint(
        "uq_legal_documents_file_sha256",
        "legal_documents",
        ["file_sha256"],
    )
    op.create_unique_constraint(
        "uq_legal_documents_jurisdiction_act_version",
        "legal_documents",
        ["jurisdiction", "act_identifier", "version"],
    )
    op.execute(
        """
        UPDATE legal_documents
        SET verification_status = CASE lower(verification_status)
            WHEN 'verified' THEN 'VERIFIED'
            WHEN 'rejected' THEN 'REJECTED'
            WHEN 'archived' THEN 'ARCHIVED'
            WHEN 'failed' THEN 'FAILED'
            WHEN 'processing' THEN 'PROCESSING'
            WHEN 'pending_review' THEN 'PENDING_REVIEW'
            WHEN 'uploaded' THEN 'UPLOADED'
            WHEN 'pending' THEN 'PENDING_REVIEW'
            ELSE upper(verification_status)
        END
        """
    )

    op.add_column("legal_provisions", sa.Column("section", sa.String(length=200), nullable=True))
    op.add_column("legal_provisions", sa.Column("page_number", sa.Integer(), nullable=True))
    op.add_column("legal_provisions", sa.Column("page_number_end", sa.Integer(), nullable=True))
    op.add_column("legal_provisions", sa.Column("chunk_index", sa.Integer(), nullable=True))
    op.add_column("legal_provisions", sa.Column("embedding_model", sa.String(length=120), nullable=True))
    op.add_column("legal_provisions", sa.Column("embedding_dimension", sa.Integer(), nullable=True))
    op.create_unique_constraint(
        "uq_legal_provisions_document_chunk", "legal_provisions", ["document_id", "chunk_index"]
    )
    op.execute(
        """
        UPDATE legal_provisions
        SET verification_status = CASE lower(verification_status)
            WHEN 'verified' THEN 'VERIFIED'
            WHEN 'pending' THEN 'PENDING_REVIEW'
            WHEN 'rejected' THEN 'REJECTED'
            WHEN 'archived' THEN 'ARCHIVED'
            ELSE upper(verification_status)
        END
        """
    )

    op.create_table(
        "document_processing_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["legal_documents.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_document_processing_jobs_document_id", "document_processing_jobs", ["document_id"])
    op.create_index(
        "ix_document_processing_jobs_document_created",
        "document_processing_jobs",
        ["document_id", "created_at"],
    )

    op.create_table(
        "legal_document_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("previous_status", sa.String(length=24), nullable=True),
        sa.Column("new_status", sa.String(length=24), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["legal_documents.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_legal_document_audit_logs_document_id", "legal_document_audit_logs", ["document_id"])
    op.create_index(
        "ix_legal_document_audit_logs_document_created",
        "legal_document_audit_logs",
        ["document_id", "created_at"],
    )
    op.create_index(
        "uq_users_single_primary_admin",
        "users",
        ["is_primary_admin"],
        unique=True,
        postgresql_where=sa.text("is_primary_admin = true"),
    )


def downgrade() -> None:
    raise RuntimeError(
        "This migration is intentionally non-destructive. Preserve legal corpus and audit data; "
        "apply a forward migration to change the schema."
    )

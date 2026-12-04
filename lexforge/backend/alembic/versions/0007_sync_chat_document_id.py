"""Ensure chat_conversations.document_id exists when 0003 ran before it was added.

Revision ID: 0007_sync_chat_document_id
Revises: 0006_rag_embedding_metadata
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0007_sync_chat_document_id"
down_revision: Union[str, None] = "0006_rag_embedding_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    chat_cols = {c["name"] for c in inspector.get_columns("chat_conversations")}
    if "document_id" not in chat_cols:
        op.add_column(
            "chat_conversations",
            sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
        op.create_foreign_key(
            "fk_chat_conversations_document_id",
            "chat_conversations",
            "legal_documents",
            ["document_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_index("ix_chat_conversations_document_id", "chat_conversations", ["document_id"])


def downgrade() -> None:
    raise RuntimeError("Forward-only schema sync migration.")

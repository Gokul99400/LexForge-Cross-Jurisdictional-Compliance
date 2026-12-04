"""Track embedding source hash and creation timestamp.

Revision ID: 0006_rag_embedding_metadata
Revises: 0005_email_otp_verification
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_rag_embedding_metadata"
down_revision: Union[str, None] = "0005_email_otp_verification"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "legal_provisions",
        sa.Column("embedding_content_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "legal_provisions",
        sa.Column("embedding_created_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("legal_provisions", "embedding_created_at")
    op.drop_column("legal_provisions", "embedding_content_hash")

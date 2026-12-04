"""Add email_verified fields on users and email_verification_codes table

Revision ID: 0005_email_otp_verification
Revises: 0004_legal_corpus_ingestion
Create Date: 2026-12-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005_email_otp_verification"
down_revision: Union[str, None] = "0004_legal_corpus_ingestion"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "users",
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_users_email_verified", "users", ["email_verified"], unique=False)

    # Existing APPROVED accounts (such as bootstrapped primary Admin) are marked verified
    op.execute(
        """
        UPDATE users
        SET email_verified = true,
            email_verified_at = COALESCE(approved_at, created_at)
        WHERE account_status = 'APPROVED'
        """
    )

    op.create_table(
        "email_verification_codes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("otp_digest", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("is_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_verification_codes_user_id", "email_verification_codes", ["user_id"], unique=False)
    op.create_index("ix_email_verification_codes_expires_at", "email_verification_codes", ["expires_at"], unique=False)
    op.create_index(
        "ix_email_verification_codes_user_created",
        "email_verification_codes",
        ["user_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_email_verification_codes_user_created", table_name="email_verification_codes")
    op.drop_index("ix_email_verification_codes_expires_at", table_name="email_verification_codes")
    op.drop_index("ix_email_verification_codes_user_id", table_name="email_verification_codes")
    op.drop_table("email_verification_codes")

    op.drop_index("ix_users_email_verified", table_name="users")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "email_verified")

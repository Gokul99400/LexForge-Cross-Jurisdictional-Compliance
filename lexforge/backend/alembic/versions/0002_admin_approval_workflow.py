"""Admin-controlled approval workflow, audit logs, and email delivery logs

Revision ID: 0002_admin_approval
Revises: 0001_initial_auth
Create Date: 2026-12-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_admin_approval"
down_revision: Union[str, None] = "0001_initial_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    # Create new account_status enum
    account_status_enum = postgresql.ENUM(
        "PENDING_APPROVAL",
        "APPROVED",
        "REJECTED",
        "SUSPENDED",
        name="account_status",
        create_type=False,
    )
    account_status_enum.create(bind, checkfirst=True)

    # Upgrade user_role enum values to uppercase canonical codes
    op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
    op.execute("ALTER TYPE user_role RENAME TO user_role_old")
    new_role_enum = postgresql.ENUM("ADMIN", "ANALYST", "LEGAL_REVIEWER", name="user_role", create_type=False)
    new_role_enum.create(bind, checkfirst=True)
    op.execute(
        """
        ALTER TABLE users
        ALTER COLUMN role TYPE user_role
        USING (
            CASE role::text
                WHEN 'Admin' THEN 'ADMIN'::user_role
                WHEN 'Legal Reviewer' THEN 'LEGAL_REVIEWER'::user_role
                ELSE 'ANALYST'::user_role
            END
        )
        """
    )
    op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'ANALYST'::user_role")
    op.execute("DROP TYPE user_role_old")

    # Add approval and suspension fields to users table
    op.add_column(
        "users",
        sa.Column(
            "account_status",
            account_status_enum,
            nullable=False,
            server_default="PENDING_APPROVAL",
        ),
    )
    op.add_column(
        "users",
        sa.Column("is_primary_admin", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column("users", sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("users", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("rejected_by", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("users", sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("rejection_reason", sa.Text(), nullable=True))

    # Migrate legacy is_active/is_verified rows cleanly if any exist
    op.execute(
        """
        UPDATE users
        SET account_status = CASE
            WHEN is_active = false THEN 'SUSPENDED'::account_status
            ELSE 'PENDING_APPROVAL'::account_status
        END
        """
    )

    op.drop_column("users", "is_active")
    op.drop_column("users", "is_verified")

    op.create_index("ix_users_account_status", "users", ["account_status"], unique=False)
    op.create_foreign_key("fk_users_approved_by", "users", "users", ["approved_by"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_users_rejected_by", "users", "users", ["rejected_by"], ["id"], ondelete="SET NULL")

    # Create approval_audit_logs table
    op.create_table(
        "approval_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("performed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("previous_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["performed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_approval_audit_logs_user_id", "approval_audit_logs", ["user_id"], unique=False)
    op.create_index("ix_approval_audit_logs_action", "approval_audit_logs", ["action"], unique=False)
    op.create_index("ix_approval_audit_logs_performed_by", "approval_audit_logs", ["performed_by"], unique=False)
    op.create_index("ix_approval_audit_logs_created_at", "approval_audit_logs", ["created_at"], unique=False)

    # Create email_delivery_logs table
    op.create_table(
        "email_delivery_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recipient", sa.String(length=255), nullable=False),
        sa.Column("email_type", sa.String(length=64), nullable=False),
        sa.Column("delivery_status", sa.String(length=32), nullable=False),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("related_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["related_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_delivery_logs_recipient", "email_delivery_logs", ["recipient"], unique=False)
    op.create_index("ix_email_delivery_logs_email_type", "email_delivery_logs", ["email_type"], unique=False)
    op.create_index("ix_email_delivery_logs_delivery_status", "email_delivery_logs", ["delivery_status"], unique=False)
    op.create_index("ix_email_delivery_logs_related_user_id", "email_delivery_logs", ["related_user_id"], unique=False)
    op.create_index("ix_email_delivery_logs_created_at", "email_delivery_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_email_delivery_logs_created_at", table_name="email_delivery_logs")
    op.drop_index("ix_email_delivery_logs_related_user_id", table_name="email_delivery_logs")
    op.drop_index("ix_email_delivery_logs_delivery_status", table_name="email_delivery_logs")
    op.drop_index("ix_email_delivery_logs_email_type", table_name="email_delivery_logs")
    op.drop_index("ix_email_delivery_logs_recipient", table_name="email_delivery_logs")
    op.drop_table("email_delivery_logs")

    op.drop_index("ix_approval_audit_logs_created_at", table_name="approval_audit_logs")
    op.drop_index("ix_approval_audit_logs_performed_by", table_name="approval_audit_logs")
    op.drop_index("ix_approval_audit_logs_action", table_name="approval_audit_logs")
    op.drop_index("ix_approval_audit_logs_user_id", table_name="approval_audit_logs")
    op.drop_table("approval_audit_logs")

    op.drop_constraint("fk_users_rejected_by", "users", type_="foreignkey")
    op.drop_constraint("fk_users_approved_by", "users", type_="foreignkey")
    op.drop_index("ix_users_account_status", table_name="users")

    op.add_column("users", sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")))

    op.drop_column("users", "rejection_reason")
    op.drop_column("users", "rejected_at")
    op.drop_column("users", "rejected_by")
    op.drop_column("users", "approved_at")
    op.drop_column("users", "approved_by")
    op.drop_column("users", "is_primary_admin")
    op.drop_column("users", "account_status")

    op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
    op.execute("ALTER TYPE user_role RENAME TO user_role_new")
    old_role_enum = postgresql.ENUM("Admin", "Analyst", "Legal Reviewer", name="user_role", create_type=False)
    old_role_enum.create(op.get_bind(), checkfirst=True)
    op.execute(
        """
        ALTER TABLE users
        ALTER COLUMN role TYPE user_role
        USING (
            CASE role::text
                WHEN 'ADMIN' THEN 'Admin'::user_role
                WHEN 'LEGAL_REVIEWER' THEN 'Legal Reviewer'::user_role
                ELSE 'Analyst'::user_role
            END
        )
        """
    )
    op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'Analyst'::user_role")
    op.execute("DROP TYPE user_role_new")

    postgresql.ENUM(
        "PENDING_APPROVAL",
        "APPROVED",
        "REJECTED",
        "SUSPENDED",
        name="account_status",
    ).drop(op.get_bind(), checkfirst=True)

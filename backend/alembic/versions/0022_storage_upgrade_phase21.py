"""storage upgrade: versions, upload sessions, variants

Revision ID: 0022_storage_upgrade_phase21
Revises: 0021_stored_files_r2
Create Date: 2026-06-01 14:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0022_storage_upgrade_phase21"
down_revision = "0021_stored_files_r2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "file_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stored_file_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("variant_keys", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["stored_file_id"], ["stored_files.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_file_versions_stored_file_id", "file_versions", ["stored_file_id"])
    op.create_index("ix_file_versions_is_active", "file_versions", ["is_active"])

    op.add_column(
        "stored_files",
        sa.Column("version_count", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "stored_files",
        sa.Column("variant_keys", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "stored_files",
        sa.Column("active_version_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_stored_files_active_version",
        "stored_files",
        "file_versions",
        ["active_version_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "file_upload_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("file_type", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pending_file_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_file_upload_sessions_tenant_id", "file_upload_sessions", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_file_upload_sessions_tenant_id", table_name="file_upload_sessions")
    op.drop_table("file_upload_sessions")
    op.drop_constraint("fk_stored_files_active_version", "stored_files", type_="foreignkey")
    op.drop_column("stored_files", "active_version_id")
    op.drop_column("stored_files", "variant_keys")
    op.drop_column("stored_files", "version_count")
    op.drop_index("ix_file_versions_is_active", table_name="file_versions")
    op.drop_index("ix_file_versions_stored_file_id", table_name="file_versions")
    op.drop_table("file_versions")

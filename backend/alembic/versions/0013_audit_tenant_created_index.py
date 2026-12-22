"""Optional composite index for tenant-scoped audit pagination (Phase 12)."""

from alembic import op
import sqlalchemy as sa

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def _pg_index_exists(bind, name: str) -> bool:
    row = bind.execute(
        sa.text(
            "SELECT 1 FROM pg_indexes "
            "WHERE schemaname = current_schema() AND indexname = :n"
        ),
        {"n": name},
    ).fetchone()
    return row is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _pg_index_exists(bind, "ix_audit_logs_tenant_created"):
        op.create_index(
            "ix_audit_logs_tenant_created",
            "audit_logs",
            ["tenant_id", "created_at"],
            unique=False,
            postgresql_ops={"created_at": "DESC"},
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _pg_index_exists(bind, "ix_audit_logs_tenant_created"):
        op.drop_index("ix_audit_logs_tenant_created", table_name="audit_logs")

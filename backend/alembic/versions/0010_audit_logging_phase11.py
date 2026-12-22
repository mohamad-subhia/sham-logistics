"""Phase 11: audit logging extensions and shipment history tables.

Revision ID: 0010
Revises: 0009
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def _pg_index_exists(bind, name: str) -> bool:
    r = bind.execute(
        sa.text(
            "SELECT 1 FROM pg_indexes WHERE schemaname = current_schema() AND indexname = :n"
        ),
        {"n": name},
    ).fetchone()
    return r is not None


def _ensure_index(bind, name: str, table: str, columns: list[str], **kw) -> None:
    if not _pg_index_exists(bind, name):
        op.create_index(name, table, columns, **kw)


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    if insp.has_table("audit_logs"):
        cols = {c["name"] for c in insp.get_columns("audit_logs")}
        if "user_id" in cols and "actor_user_id" not in cols:
            op.alter_column(
                "audit_logs",
                "user_id",
                new_column_name="actor_user_id",
                existing_type=postgresql.UUID(as_uuid=True),
            )
        if "actor_role" not in cols:
            op.add_column(
                "audit_logs",
                sa.Column("actor_role", sa.String(length=64), nullable=True),
            )
        _ensure_index(
            bind,
            "ix_audit_logs_actor_user_id",
            "audit_logs",
            ["actor_user_id"],
        )
        _ensure_index(
            bind,
            "ix_audit_logs_tenant_id",
            "audit_logs",
            ["tenant_id"],
        )

    if not insp.has_table("shipment_change_logs"):
        op.create_table(
            "shipment_change_logs",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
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
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("actor_role", sa.String(length=64), nullable=True),
            sa.Column("change_type", sa.String(length=64), nullable=False),
            sa.Column("field_name", sa.String(length=128), nullable=True),
            sa.Column("old_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("ip_address", sa.String(length=45), nullable=True),
            sa.Column("user_agent", sa.Text(), nullable=True),
            sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(
            bind,
            "ix_shipment_change_logs_tenant_id",
            "shipment_change_logs",
            ["tenant_id"],
        )
        _ensure_index(
            bind,
            "ix_shipment_change_logs_shipment_id",
            "shipment_change_logs",
            ["shipment_id"],
        )
        _ensure_index(
            bind,
            "ix_shipment_change_logs_created_at",
            "shipment_change_logs",
            ["created_at"],
        )
        _ensure_index(
            bind,
            "ix_shipment_change_logs_actor_user_id",
            "shipment_change_logs",
            ["actor_user_id"],
        )

    if not insp.has_table("entity_activity_logs"):
        op.create_table(
            "entity_activity_logs",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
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
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("actor_role", sa.String(length=64), nullable=True),
            sa.Column("entity_type", sa.String(length=100), nullable=False),
            sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("action", sa.String(length=100), nullable=False),
            sa.Column("old_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("ip_address", sa.String(length=45), nullable=True),
            sa.Column("user_agent", sa.Text(), nullable=True),
            sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(
            bind,
            "ix_entity_activity_logs_tenant_id",
            "entity_activity_logs",
            ["tenant_id"],
        )
        _ensure_index(
            bind,
            "ix_entity_activity_logs_entity",
            "entity_activity_logs",
            ["entity_type", "entity_id"],
        )
        _ensure_index(
            bind,
            "ix_entity_activity_logs_created_at",
            "entity_activity_logs",
            ["created_at"],
        )
        _ensure_index(
            bind,
            "ix_entity_activity_logs_actor_user_id",
            "entity_activity_logs",
            ["actor_user_id"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    if insp.has_table("entity_activity_logs"):
        for idx in (
            "ix_entity_activity_logs_actor_user_id",
            "ix_entity_activity_logs_created_at",
            "ix_entity_activity_logs_entity",
            "ix_entity_activity_logs_tenant_id",
        ):
            if _pg_index_exists(bind, idx):
                op.drop_index(idx, table_name="entity_activity_logs")
        op.drop_table("entity_activity_logs")

    if insp.has_table("shipment_change_logs"):
        for idx in (
            "ix_shipment_change_logs_actor_user_id",
            "ix_shipment_change_logs_created_at",
            "ix_shipment_change_logs_shipment_id",
            "ix_shipment_change_logs_tenant_id",
        ):
            if _pg_index_exists(bind, idx):
                op.drop_index(idx, table_name="shipment_change_logs")
        op.drop_table("shipment_change_logs")

    if insp.has_table("audit_logs"):
        cols = {c["name"] for c in insp.get_columns("audit_logs")}
        if "actor_role" in cols:
            op.drop_column("audit_logs", "actor_role")
        if "actor_user_id" in cols and "user_id" not in cols:
            op.alter_column(
                "audit_logs",
                "actor_user_id",
                new_column_name="user_id",
                existing_type=postgresql.UUID(as_uuid=True),
            )
        for idx in ("ix_audit_logs_actor_user_id", "ix_audit_logs_tenant_id"):
            if _pg_index_exists(bind, idx):
                op.drop_index(idx, table_name="audit_logs")

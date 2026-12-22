"""Phase 14: dispatch operations tables (notes, escalations, activity)."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def _create_enum(bind, name: str, labels: tuple[str, ...]) -> None:
    labels_sql = ", ".join(f"'{label}'" for label in labels)
    bind.execute(sa.text(f"CREATE TYPE {name} AS ENUM ({labels_sql})"))


def upgrade() -> None:
    bind = op.get_bind()

    _create_enum(
        bind,
        "dispatchescalationstatus",
        ("open", "in_progress", "resolved", "cancelled"),
    )
    _create_enum(
        bind,
        "dispatchescalationpriority",
        ("low", "medium", "high", "critical"),
    )
    _create_enum(
        bind,
        "dispatchactivitytype",
        (
            "note_added",
            "bulk_assign",
            "reassign",
            "escalation_created",
            "escalation_updated",
            "delay_handled",
            "override_assignment",
        ),
    )

    escalation_status = postgresql.ENUM(
        "open",
        "in_progress",
        "resolved",
        "cancelled",
        name="dispatchescalationstatus",
        create_type=False,
    )
    escalation_priority = postgresql.ENUM(
        "low",
        "medium",
        "high",
        "critical",
        name="dispatchescalationpriority",
        create_type=False,
    )
    activity_type = postgresql.ENUM(
        "note_added",
        "bulk_assign",
        "reassign",
        "escalation_created",
        "escalation_updated",
        "delay_handled",
        "override_assignment",
        name="dispatchactivitytype",
        create_type=False,
    )

    op.create_table(
        "dispatch_notes",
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
        sa.Column("author_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default="true"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dispatch_notes_tenant_id", "dispatch_notes", ["tenant_id"])
    op.create_index("ix_dispatch_notes_shipment_id", "dispatch_notes", ["shipment_id"])

    op.create_table(
        "dispatch_escalations",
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
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("priority", escalation_priority, nullable=False, server_default="medium"),
        sa.Column("status", escalation_status, nullable=False, server_default="open"),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dispatch_escalations_tenant_id", "dispatch_escalations", ["tenant_id"])
    op.create_index("ix_dispatch_escalations_shipment_id", "dispatch_escalations", ["shipment_id"])
    op.create_index("ix_dispatch_escalations_status", "dispatch_escalations", ["status"])

    op.create_table(
        "dispatch_activity",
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
        sa.Column("activity_type", activity_type, nullable=False),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dispatch_activity_tenant_id", "dispatch_activity", ["tenant_id"])
    op.create_index("ix_dispatch_activity_type", "dispatch_activity", ["activity_type"])


def downgrade() -> None:
    op.drop_index("ix_dispatch_activity_type", table_name="dispatch_activity")
    op.drop_index("ix_dispatch_activity_tenant_id", table_name="dispatch_activity")
    op.drop_table("dispatch_activity")

    op.drop_index("ix_dispatch_escalations_status", table_name="dispatch_escalations")
    op.drop_index("ix_dispatch_escalations_shipment_id", table_name="dispatch_escalations")
    op.drop_index("ix_dispatch_escalations_tenant_id", table_name="dispatch_escalations")
    op.drop_table("dispatch_escalations")

    op.drop_index("ix_dispatch_notes_shipment_id", table_name="dispatch_notes")
    op.drop_index("ix_dispatch_notes_tenant_id", table_name="dispatch_notes")
    op.drop_table("dispatch_notes")

    bind = op.get_bind()
    bind.execute(sa.text("DROP TYPE IF EXISTS dispatchactivitytype"))
    bind.execute(sa.text("DROP TYPE IF EXISTS dispatchescalationpriority"))
    bind.execute(sa.text("DROP TYPE IF EXISTS dispatchescalationstatus"))

"""Phase 13: warehouse operations tables (tasks, transfers, activity)."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def _create_enum(bind, name: str, labels: tuple[str, ...]) -> None:
    labels_sql = ", ".join(f"'{label}'" for label in labels)
    bind.execute(sa.text(f"CREATE TYPE {name} AS ENUM ({labels_sql})"))


def upgrade() -> None:
    bind = op.get_bind()

    _create_enum(
        bind,
        "warehousetasktype",
        (
            "receive",
            "move_to_storage",
            "prepare_dispatch",
            "load_vehicle",
            "scan_verify",
            "transfer",
        ),
    )
    _create_enum(
        bind,
        "warehousetaskstatus",
        ("pending", "in_progress", "completed", "cancelled"),
    )
    _create_enum(
        bind,
        "warehousetransferstatus",
        ("pending", "in_transit", "completed", "cancelled"),
    )
    _create_enum(
        bind,
        "warehouseactivitytype",
        (
            "receive",
            "move_to_storage",
            "prepare_dispatch",
            "load_vehicle",
            "transfer",
            "scan",
            "verify",
        ),
    )

    task_type = postgresql.ENUM(
        "receive",
        "move_to_storage",
        "prepare_dispatch",
        "load_vehicle",
        "scan_verify",
        "transfer",
        name="warehousetasktype",
        create_type=False,
    )
    task_status = postgresql.ENUM(
        "pending",
        "in_progress",
        "completed",
        "cancelled",
        name="warehousetaskstatus",
        create_type=False,
    )
    transfer_status = postgresql.ENUM(
        "pending",
        "in_transit",
        "completed",
        "cancelled",
        name="warehousetransferstatus",
        create_type=False,
    )
    activity_type = postgresql.ENUM(
        "receive",
        "move_to_storage",
        "prepare_dispatch",
        "load_vehicle",
        "transfer",
        "scan",
        "verify",
        name="warehouseactivitytype",
        create_type=False,
    )

    op.create_table(
        "warehouse_tasks",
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
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_type", task_type, nullable=False),
        sa.Column("status", task_status, nullable=False, server_default="pending"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("assigned_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_warehouse_tasks_tenant_id", "warehouse_tasks", ["tenant_id"])
    op.create_index("ix_warehouse_tasks_warehouse_id", "warehouse_tasks", ["warehouse_id"])
    op.create_index("ix_warehouse_tasks_status", "warehouse_tasks", ["status"])
    op.create_index("ix_warehouse_tasks_assigned_to", "warehouse_tasks", ["assigned_to_user_id"])

    op.create_table(
        "warehouse_transfers",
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
        sa.Column("source_warehouse_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("destination_warehouse_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", transfer_status, nullable=False, server_default="pending"),
        sa.Column("initiated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("completed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["destination_warehouse_id"],
            ["warehouses.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["initiated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["completed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_warehouse_transfers_tenant_id", "warehouse_transfers", ["tenant_id"])
    op.create_index(
        "ix_warehouse_transfers_shipment_id",
        "warehouse_transfers",
        ["shipment_id"],
    )

    op.create_table(
        "warehouse_activity",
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
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("activity_type", activity_type, nullable=False),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("transfer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("scan_code", sa.String(length=100), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["warehouse_tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["transfer_id"], ["warehouse_transfers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_warehouse_activity_tenant_id", "warehouse_activity", ["tenant_id"])
    op.create_index(
        "ix_warehouse_activity_warehouse_id",
        "warehouse_activity",
        ["warehouse_id"],
    )
    op.create_index("ix_warehouse_activity_scan_code", "warehouse_activity", ["scan_code"])


def downgrade() -> None:
    op.drop_index("ix_warehouse_activity_scan_code", table_name="warehouse_activity")
    op.drop_index("ix_warehouse_activity_warehouse_id", table_name="warehouse_activity")
    op.drop_index("ix_warehouse_activity_tenant_id", table_name="warehouse_activity")
    op.drop_table("warehouse_activity")

    op.drop_index("ix_warehouse_transfers_shipment_id", table_name="warehouse_transfers")
    op.drop_index("ix_warehouse_transfers_tenant_id", table_name="warehouse_transfers")
    op.drop_table("warehouse_transfers")

    op.drop_index("ix_warehouse_tasks_assigned_to", table_name="warehouse_tasks")
    op.drop_index("ix_warehouse_tasks_status", table_name="warehouse_tasks")
    op.drop_index("ix_warehouse_tasks_warehouse_id", table_name="warehouse_tasks")
    op.drop_index("ix_warehouse_tasks_tenant_id", table_name="warehouse_tasks")
    op.drop_table("warehouse_tasks")

    bind = op.get_bind()
    for enum_name in (
        "warehouseactivitytype",
        "warehousetransferstatus",
        "warehousetaskstatus",
        "warehousetasktype",
    ):
        bind.execute(sa.text(f"DROP TYPE IF EXISTS {enum_name} CASCADE"))

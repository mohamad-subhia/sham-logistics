"""Schema hardening: tenant isolation columns, sessions, stripe webhooks, indexes.

Revision ID: 0005
Revises: 0004
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _add_enum_value(bind, typ: str, value: str) -> None:
    """Add enum label if missing (PostgreSQL 15+ IF NOT EXISTS)."""
    bind.execute(sa.text(f"ALTER TYPE {typ} ADD VALUE IF NOT EXISTS '{value}'"))


def _has_column(insp, table: str, column: str) -> bool:
    if not insp.has_table(table):
        return False
    return any(c["name"] == column for c in insp.get_columns(table))


def _column_nullable(insp, table: str, column: str) -> bool | None:
    if not insp.has_table(table):
        return None
    for c in insp.get_columns(table):
        if c["name"] == column:
            return bool(c.get("nullable", True))
    return None


def _pg_constraint_exists(bind, name: str) -> bool:
    r = bind.execute(
        sa.text("SELECT 1 FROM pg_constraint WHERE conname = :n"),
        {"n": name},
    ).fetchone()
    return r is not None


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

    # shipmentstatus: ORM uses lowercase value "assigned"; some DBs also need uppercase
    # "ASSIGNED" (legacy / Adminer fixes). Both labels are distinct in PostgreSQL.
    for ev in (
        ("billingplan", "starter"),
        ("billingplan", "business"),
        ("shipmentstatus", "assigned"),
        ("shipmentstatus", "ASSIGNED"),
        ("userrole", "platform_admin"),
        ("userrole", "org_admin"),
        ("userrole", "warehouse_staff"),
    ):
        try:
            _add_enum_value(bind, ev[0], ev[1])
        except Exception:
            pass

    if not _has_column(insp, "tenants", "deleted_at"):
        op.add_column(
            "tenants", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)
        )

    if not _has_column(insp, "users", "failed_login_attempts"):
        op.add_column(
            "users",
            sa.Column(
                "failed_login_attempts",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
        )
    if not _has_column(insp, "users", "locked_until"):
        op.add_column(
            "users",
            sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        )
    if not _has_column(insp, "users", "deleted_at"):
        op.add_column(
            "users",
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        )
    insp = inspect(bind)
    if _has_column(insp, "users", "failed_login_attempts"):
        op.alter_column("users", "failed_login_attempts", server_default=None)

    if not _has_column(insp, "warehouses", "updated_at"):
        op.add_column(
            "warehouses",
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
    if not _has_column(insp, "warehouses", "latitude"):
        op.add_column(
            "warehouses", sa.Column("latitude", sa.Numeric(10, 7), nullable=True)
        )
    if not _has_column(insp, "warehouses", "longitude"):
        op.add_column(
            "warehouses", sa.Column("longitude", sa.Numeric(10, 7), nullable=True)
        )
    if not _has_column(insp, "warehouses", "is_active"):
        op.add_column(
            "warehouses",
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
            ),
        )
    if not _has_column(insp, "warehouses", "deleted_at"):
        op.add_column(
            "warehouses",
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        )
    insp = inspect(bind)
    if _has_column(insp, "warehouses", "is_active"):
        op.alter_column("warehouses", "is_active", server_default=None)
    if _has_column(insp, "warehouses", "updated_at"):
        op.alter_column("warehouses", "updated_at", server_default=None)

    ship_cols: list[tuple[str, sa.Column]] = [
        ("warehouse_id", sa.Column("warehouse_id", postgresql.UUID(as_uuid=True), nullable=True)),
        ("created_by", sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True)),
        ("updated_by", sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True)),
        ("deleted_at", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)),
        ("origin_address", sa.Column("origin_address", sa.Text(), nullable=True)),
        ("destination_address", sa.Column("destination_address", sa.Text(), nullable=True)),
        ("origin_latitude", sa.Column("origin_latitude", sa.Numeric(10, 7), nullable=True)),
        ("origin_longitude", sa.Column("origin_longitude", sa.Numeric(10, 7), nullable=True)),
        (
            "destination_latitude",
            sa.Column("destination_latitude", sa.Numeric(10, 7), nullable=True),
        ),
        (
            "destination_longitude",
            sa.Column("destination_longitude", sa.Numeric(10, 7), nullable=True),
        ),
        ("current_latitude", sa.Column("current_latitude", sa.Numeric(10, 7), nullable=True)),
        ("current_longitude", sa.Column("current_longitude", sa.Numeric(10, 7), nullable=True)),
        (
            "expected_delivery_at",
            sa.Column("expected_delivery_at", sa.DateTime(timezone=True), nullable=True),
        ),
        ("delivered_at", sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True)),
    ]
    for col_name, col in ship_cols:
        if not _has_column(insp, "shipments", col_name):
            op.add_column("shipments", col)

    insp = inspect(bind)
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'shipments' AND column_name = 'ai_risk_factors'
              AND udt_name = 'json'
          ) THEN
            ALTER TABLE shipments
            ALTER COLUMN ai_risk_factors TYPE jsonb USING ai_risk_factors::jsonb;
          END IF;
        END $$;
        """
    )

    op.execute(
        sa.text("ALTER TABLE shipments DROP CONSTRAINT IF EXISTS shipments_customer_id_fkey")
    )
    insp = inspect(bind)
    if _column_nullable(insp, "shipments", "customer_id") is False:
        op.alter_column(
            "shipments",
            "customer_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=True,
        )
    if not _pg_constraint_exists(bind, "shipments_customer_id_fkey"):
        op.create_foreign_key(
            "shipments_customer_id_fkey",
            "shipments",
            "users",
            ["customer_id"],
            ["id"],
            ondelete="SET NULL",
        )

    if not _pg_constraint_exists(bind, "fk_shipments_warehouse_id"):
        op.create_foreign_key(
            "fk_shipments_warehouse_id",
            "shipments",
            "warehouses",
            ["warehouse_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if not _pg_constraint_exists(bind, "fk_shipments_created_by"):
        op.create_foreign_key(
            "fk_shipments_created_by",
            "shipments",
            "users",
            ["created_by"],
            ["id"],
            ondelete="SET NULL",
        )
    if not _pg_constraint_exists(bind, "fk_shipments_updated_by"):
        op.create_foreign_key(
            "fk_shipments_updated_by",
            "shipments",
            "users",
            ["updated_by"],
            ["id"],
            ondelete="SET NULL",
        )

    insp = inspect(bind)
    if not _has_column(insp, "tracking_events", "driver_id"):
        op.add_column(
            "tracking_events",
            sa.Column("driver_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
    if not _has_column(insp, "tracking_events", "event_time"):
        op.add_column(
            "tracking_events",
            sa.Column("event_time", sa.DateTime(timezone=True), nullable=True),
        )
    if not _has_column(insp, "tracking_events", "metadata"):
        op.add_column(
            "tracking_events",
            sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        )

    insp = inspect(bind)
    if _has_column(insp, "tracking_events", "event_time"):
        if _column_nullable(insp, "tracking_events", "event_time"):
            op.execute(
                "UPDATE tracking_events SET event_time = created_at WHERE event_time IS NULL"
            )
            op.alter_column(
                "tracking_events",
                "event_time",
                existing_type=sa.DateTime(timezone=True),
                nullable=False,
            )
    if _has_column(insp, "tracking_events", "source"):
        if _column_nullable(insp, "tracking_events", "source"):
            op.execute(
                "UPDATE tracking_events SET source = COALESCE(source, 'GPS') WHERE source IS NULL"
            )
            op.alter_column(
                "tracking_events",
                "source",
                existing_type=sa.String(length=50),
                nullable=False,
                server_default="GPS",
            )

    if not _pg_constraint_exists(bind, "fk_tracking_events_driver_id"):
        op.create_foreign_key(
            "fk_tracking_events_driver_id",
            "tracking_events",
            "users",
            ["driver_id"],
            ["id"],
            ondelete="SET NULL",
        )

    insp = inspect(bind)
    if not _has_column(insp, "shipment_status_history", "tenant_id"):
        op.add_column(
            "shipment_status_history",
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
    if not _has_column(insp, "shipment_status_history", "reason"):
        op.add_column(
            "shipment_status_history", sa.Column("reason", sa.Text(), nullable=True)
        )
    if not _has_column(insp, "shipment_status_history", "metadata"):
        op.add_column(
            "shipment_status_history",
            sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        )
    if not _has_column(insp, "shipment_status_history", "created_at"):
        op.add_column(
            "shipment_status_history",
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
    if not _has_column(insp, "shipment_status_history", "updated_at"):
        op.add_column(
            "shipment_status_history",
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )

    op.execute(
        """
        UPDATE shipment_status_history ssh
        SET tenant_id = s.tenant_id
        FROM shipments s
        WHERE ssh.shipment_id = s.id AND ssh.tenant_id IS NULL
        """
    )

    insp = inspect(bind)
    if _column_nullable(insp, "shipment_status_history", "tenant_id") is True:
        op.alter_column(
            "shipment_status_history",
            "tenant_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=False,
        )
    if not _pg_constraint_exists(bind, "fk_shipment_status_history_tenant"):
        op.create_foreign_key(
            "fk_shipment_status_history_tenant",
            "shipment_status_history",
            "tenants",
            ["tenant_id"],
            ["id"],
            ondelete="CASCADE",
        )
    if _column_nullable(insp, "shipment_status_history", "old_status") is False:
        op.alter_column(
            "shipment_status_history",
            "old_status",
            existing_type=postgresql.ENUM(name="shipmentstatus", create_type=False),
            nullable=True,
        )

    insp = inspect(bind)
    if not _has_column(insp, "notifications", "tenant_id"):
        op.add_column(
            "notifications",
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
    if not _has_column(insp, "notifications", "user_id"):
        op.add_column(
            "notifications",
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        )
    if not _has_column(insp, "notifications", "subject"):
        op.add_column(
            "notifications", sa.Column("subject", sa.String(length=500), nullable=True)
        )
    if not _has_column(insp, "notifications", "body"):
        op.add_column(
            "notifications",
            sa.Column("body", sa.Text(), nullable=False, server_default=""),
        )
    if not _has_column(insp, "notifications", "error_message"):
        op.add_column(
            "notifications", sa.Column("error_message", sa.Text(), nullable=True)
        )
    if not _has_column(insp, "notifications", "updated_at"):
        op.add_column(
            "notifications",
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
    insp = inspect(bind)
    if _has_column(insp, "notifications", "body"):
        op.alter_column("notifications", "body", server_default=None)
    if _has_column(insp, "notifications", "updated_at"):
        op.alter_column("notifications", "updated_at", server_default=None)

    op.execute(
        """
        UPDATE notifications n
        SET tenant_id = s.tenant_id
        FROM shipments s
        WHERE n.shipment_id = s.id AND n.tenant_id IS NULL
        """
    )

    insp = inspect(bind)
    if _column_nullable(insp, "notifications", "tenant_id") is True:
        op.alter_column(
            "notifications",
            "tenant_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=False,
        )
    if not _pg_constraint_exists(bind, "fk_notifications_tenant"):
        op.create_foreign_key(
            "fk_notifications_tenant",
            "notifications",
            "tenants",
            ["tenant_id"],
            ["id"],
            ondelete="CASCADE",
        )
    if not _pg_constraint_exists(bind, "fk_notifications_user"):
        op.create_foreign_key(
            "fk_notifications_user",
            "notifications",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if _column_nullable(insp, "notifications", "shipment_id") is False:
        op.alter_column(
            "notifications",
            "shipment_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=True,
        )

    if not _has_column(insp, "subscriptions", "cancelled_at"):
        op.add_column(
            "subscriptions",
            sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        )
    if not _has_column(insp, "subscriptions", "user_usage"):
        op.add_column(
            "subscriptions",
            sa.Column(
                "user_usage",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
        )
    if not _has_column(insp, "subscriptions", "shipment_usage"):
        op.add_column(
            "subscriptions",
            sa.Column(
                "shipment_usage",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
        )
    insp = inspect(bind)
    op.execute(
        "UPDATE subscriptions SET shipment_usage = shipments_used WHERE shipment_usage = 0"
    )
    if _has_column(insp, "subscriptions", "user_usage"):
        op.alter_column("subscriptions", "user_usage", server_default=None)
    if _has_column(insp, "subscriptions", "shipment_usage"):
        op.alter_column("subscriptions", "shipment_usage", server_default=None)

    if not _has_column(insp, "billing_plans", "code"):
        op.add_column(
            "billing_plans", sa.Column("code", sa.String(length=64), nullable=True)
        )
    if not _has_column(insp, "billing_plans", "description"):
        op.add_column("billing_plans", sa.Column("description", sa.Text(), nullable=True))
    if not _has_column(insp, "billing_plans", "ai_enabled"):
        op.add_column(
            "billing_plans",
            sa.Column(
                "ai_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if not _has_column(insp, "billing_plans", "realtime_tracking_enabled"):
        op.add_column(
            "billing_plans",
            sa.Column(
                "realtime_tracking_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    insp = inspect(bind)
    op.execute(
        """
        UPDATE billing_plans
        SET
          code = COALESCE(code, LOWER(REPLACE(plan_type::text, ' ', '_')) || '-' || SUBSTRING(id::text, 1, 8)),
          description = COALESCE(description, name)
        """
    )
    if not _pg_constraint_exists(bind, "uq_billing_plans_code"):
        op.create_unique_constraint("uq_billing_plans_code", "billing_plans", ["code"])
    if _has_column(insp, "billing_plans", "ai_enabled"):
        op.alter_column("billing_plans", "ai_enabled", server_default=None)
    if _has_column(insp, "billing_plans", "realtime_tracking_enabled"):
        op.alter_column(
            "billing_plans", "realtime_tracking_enabled", server_default=None
        )

    op.execute(
        """
        UPDATE shipments SET
          origin_address = COALESCE(origin_address, origin->>'address'),
          destination_address = COALESCE(destination_address, destination->>'address'),
          origin_latitude = COALESCE(origin_latitude, (origin->>'lat')::numeric),
          origin_longitude = COALESCE(origin_longitude, (origin->>'lng')::numeric),
          destination_latitude = COALESCE(destination_latitude, (destination->>'lat')::numeric),
          destination_longitude = COALESCE(destination_longitude, (destination->>'lng')::numeric),
          expected_delivery_at = COALESCE(expected_delivery_at, estimated_delivery),
          delivered_at = COALESCE(delivered_at, actual_delivery)
        """
    )

    insp = inspect(bind)
    if not insp.has_table("audit_logs"):
        op.create_table(
            "audit_logs",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("action", sa.String(length=100), nullable=False),
            sa.Column("entity_type", sa.String(length=100), nullable=False),
            sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("ip_address", sa.String(length=45), nullable=True),
            sa.Column("user_agent", sa.Text(), nullable=True),
            sa.Column("old_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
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
            sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )

    if not insp.has_table("user_sessions"):
        op.create_table(
            "user_sessions",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("ip_address", sa.String(length=45), nullable=True),
            sa.Column("user_agent", sa.Text(), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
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
            sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    if not insp.has_table("password_reset_tokens"):
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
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
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    if not insp.has_table("email_verification_tokens"):
        op.create_table(
            "email_verification_tokens",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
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
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )

    if not insp.has_table("stripe_webhook_events"):
        op.create_table(
            "stripe_webhook_events",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("stripe_event_id", sa.String(length=255), nullable=False),
            sa.Column("event_type", sa.String(length=120), nullable=False),
            sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("processing_error", sa.Text(), nullable=True),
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
            sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "stripe_event_id", name="uq_stripe_webhook_events_stripe_event_id"
            ),
        )

    _ensure_index(bind, "ix_users_tenant_id_email", "users", ["tenant_id", "email"])
    _ensure_index(bind, "ix_users_tenant_role", "users", ["tenant_id", "role"])
    _ensure_index(bind, "ix_users_tenant_active", "users", ["tenant_id", "is_active"])
    _ensure_index(bind, "ix_warehouses_tenant_active", "warehouses", ["tenant_id", "is_active"])
    _ensure_index(bind, "ix_shipments_tenant_status", "shipments", ["tenant_id", "status"])
    _ensure_index(bind, "ix_shipments_tenant_driver", "shipments", ["tenant_id", "driver_id"])
    _ensure_index(
        bind, "ix_shipments_tenant_customer", "shipments", ["tenant_id", "customer_id"]
    )
    _ensure_index(
        bind, "ix_shipments_tenant_warehouse", "shipments", ["tenant_id", "warehouse_id"]
    )
    _ensure_index(
        bind,
        "ix_shipments_expected_delivery",
        "shipments",
        ["expected_delivery_at"],
    )
    _ensure_index(
        bind,
        "ix_tracking_events_tenant_shipment_time",
        "tracking_events",
        ["tenant_id", "shipment_id", "event_time"],
    )
    _ensure_index(
        bind, "ix_tracking_events_event_time", "tracking_events", ["event_time"]
    )
    _ensure_index(
        bind,
        "ix_shipment_status_history_tenant",
        "shipment_status_history",
        ["tenant_id"],
    )
    _ensure_index(
        bind,
        "ix_shipment_status_history_tenant_shipment",
        "shipment_status_history",
        ["tenant_id", "shipment_id"],
    )
    _ensure_index(
        bind,
        "ix_shipment_status_history_changed_at",
        "shipment_status_history",
        ["changed_at"],
    )
    _ensure_index(bind, "ix_notifications_status", "notifications", ["status"])
    _ensure_index(bind, "ix_notifications_created_at", "notifications", ["created_at"])
    _ensure_index(bind, "ix_notifications_tenant_id", "notifications", ["tenant_id"])
    _ensure_index(
        bind, "ix_subscriptions_stripe_customer", "subscriptions", ["stripe_customer_id"]
    )
    _ensure_index(
        bind, "ix_subscriptions_stripe_sub", "subscriptions", ["stripe_subscription_id"]
    )
    _ensure_index(
        bind,
        "ix_billing_events_tenant_created",
        "billing_events",
        ["tenant_id", "created_at"],
    )
    _ensure_index(
        bind, "ix_stripe_webhook_events_tenant", "stripe_webhook_events", ["tenant_id"]
    )
    _ensure_index(
        bind, "ix_stripe_webhook_events_type", "stripe_webhook_events", ["event_type"]
    )
    _ensure_index(
        bind,
        "ix_stripe_webhook_events_created",
        "stripe_webhook_events",
        ["created_at"],
    )
    _ensure_index(
        bind, "ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"]
    )
    _ensure_index(bind, "ix_audit_logs_created", "audit_logs", ["created_at"])
    _ensure_index(
        bind, "ix_user_sessions_token_hash", "user_sessions", ["token_hash"]
    )


def downgrade() -> None:
    op.drop_index("ix_user_sessions_token_hash", table_name="user_sessions")
    op.drop_index("ix_audit_logs_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_index("ix_stripe_webhook_events_created", table_name="stripe_webhook_events")
    op.drop_index("ix_stripe_webhook_events_type", table_name="stripe_webhook_events")
    op.drop_index("ix_stripe_webhook_events_tenant", table_name="stripe_webhook_events")
    op.drop_index("ix_billing_events_tenant_created", table_name="billing_events")
    op.drop_index("ix_subscriptions_stripe_sub", table_name="subscriptions")
    op.drop_index("ix_subscriptions_stripe_customer", table_name="subscriptions")
    op.drop_index("ix_notifications_tenant_id", table_name="notifications")
    op.drop_index("ix_notifications_created_at", table_name="notifications")
    op.drop_index("ix_notifications_status", table_name="notifications")
    op.drop_index("ix_shipment_status_history_changed_at", table_name="shipment_status_history")
    op.drop_index("ix_shipment_status_history_tenant_shipment", table_name="shipment_status_history")
    op.drop_index("ix_shipment_status_history_tenant", table_name="shipment_status_history")
    op.drop_index("ix_tracking_events_event_time", table_name="tracking_events")
    op.drop_index("ix_tracking_events_tenant_shipment_time", table_name="tracking_events")
    op.drop_index("ix_shipments_expected_delivery", table_name="shipments")
    op.drop_index("ix_shipments_tenant_warehouse", table_name="shipments")
    op.drop_index("ix_shipments_tenant_customer", table_name="shipments")
    op.drop_index("ix_shipments_tenant_driver", table_name="shipments")
    op.drop_index("ix_shipments_tenant_status", table_name="shipments")
    op.drop_index("ix_warehouses_tenant_active", table_name="warehouses")
    op.drop_index("ix_users_tenant_active", table_name="users")
    op.drop_index("ix_users_tenant_role", table_name="users")
    op.drop_index("ix_users_tenant_id_email", table_name="users")

    op.drop_table("stripe_webhook_events")
    op.drop_table("email_verification_tokens")
    op.drop_table("password_reset_tokens")
    op.drop_table("user_sessions")
    op.drop_table("audit_logs")

    op.drop_constraint("uq_billing_plans_code", "billing_plans", type_="unique")
    op.drop_column("billing_plans", "realtime_tracking_enabled")
    op.drop_column("billing_plans", "ai_enabled")
    op.drop_column("billing_plans", "description")
    op.drop_column("billing_plans", "code")

    op.drop_column("subscriptions", "shipment_usage")
    op.drop_column("subscriptions", "user_usage")
    op.drop_column("subscriptions", "cancelled_at")

    op.alter_column(
        "notifications",
        "shipment_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
    op.drop_constraint("fk_notifications_user", "notifications", type_="foreignkey")
    op.drop_constraint("fk_notifications_tenant", "notifications", type_="foreignkey")
    op.drop_column("notifications", "updated_at")
    op.drop_column("notifications", "error_message")
    op.drop_column("notifications", "body")
    op.drop_column("notifications", "subject")
    op.drop_column("notifications", "user_id")
    op.drop_column("notifications", "tenant_id")

    op.alter_column(
        "shipment_status_history",
        "old_status",
        existing_type=postgresql.ENUM(name="shipmentstatus", create_type=False),
        nullable=False,
    )
    op.drop_constraint("fk_shipment_status_history_tenant", "shipment_status_history", type_="foreignkey")
    op.drop_column("shipment_status_history", "updated_at")
    op.drop_column("shipment_status_history", "created_at")
    op.drop_column("shipment_status_history", "metadata")
    op.drop_column("shipment_status_history", "reason")
    op.drop_column("shipment_status_history", "tenant_id")

    op.drop_constraint("fk_tracking_events_driver_id", "tracking_events", type_="foreignkey")
    op.alter_column("tracking_events", "source", existing_type=sa.String(50), nullable=True, server_default=None)
    op.alter_column(
        "tracking_events",
        "event_time",
        existing_type=sa.DateTime(timezone=True),
        nullable=True,
    )
    op.drop_column("tracking_events", "metadata")
    op.drop_column("tracking_events", "event_time")
    op.drop_column("tracking_events", "driver_id")

    op.drop_constraint("fk_shipments_updated_by", "shipments", type_="foreignkey")
    op.drop_constraint("fk_shipments_created_by", "shipments", type_="foreignkey")
    op.drop_constraint("fk_shipments_warehouse_id", "shipments", type_="foreignkey")
    op.drop_constraint("shipments_customer_id_fkey", "shipments", type_="foreignkey")
    op.alter_column("shipments", "customer_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)
    op.create_foreign_key(
        "shipments_customer_id_fkey",
        "shipments",
        "users",
        ["customer_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'shipments' AND column_name = 'ai_risk_factors'
              AND udt_name = 'jsonb'
          ) THEN
            ALTER TABLE shipments
            ALTER COLUMN ai_risk_factors TYPE json USING ai_risk_factors::json;
          END IF;
        END $$;
        """
    )

    op.drop_column("shipments", "delivered_at")
    op.drop_column("shipments", "expected_delivery_at")
    op.drop_column("shipments", "current_longitude")
    op.drop_column("shipments", "current_latitude")
    op.drop_column("shipments", "destination_longitude")
    op.drop_column("shipments", "destination_latitude")
    op.drop_column("shipments", "origin_longitude")
    op.drop_column("shipments", "origin_latitude")
    op.drop_column("shipments", "destination_address")
    op.drop_column("shipments", "origin_address")
    op.drop_column("shipments", "deleted_at")
    op.drop_column("shipments", "updated_by")
    op.drop_column("shipments", "created_by")
    op.drop_column("shipments", "warehouse_id")

    op.drop_column("warehouses", "deleted_at")
    op.drop_column("warehouses", "is_active")
    op.drop_column("warehouses", "longitude")
    op.drop_column("warehouses", "latitude")
    op.drop_column("warehouses", "updated_at")

    op.drop_column("users", "deleted_at")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")

    op.drop_column("tenants", "deleted_at")

"""Phase 12: normalize PostgreSQL enum labels to lowercase ORM values.

Canonical strategy: PostgreSQL stores Python enum `.value` (lowercase snake_case).
Legacy UPPERCASE labels remain in the type but are no longer written by the ORM.
"""

from alembic import op
import sqlalchemy as sa

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

# (pg_type, lowercase_label)
_ENUM_LABELS: list[tuple[str, str]] = [
    ("billingplan", "free"),
    ("billingplan", "starter"),
    ("billingplan", "pro"),
    ("billingplan", "business"),
    ("billingplan", "enterprise"),
    ("userrole", "super_admin"),
    ("userrole", "platform_admin"),
    ("userrole", "admin"),
    ("userrole", "org_admin"),
    ("userrole", "logistics_manager"),
    ("userrole", "manufacturer"),
    ("userrole", "warehouse_staff"),
    ("userrole", "driver"),
    ("userrole", "customer"),
    ("shipmentstatus", "created"),
    ("shipmentstatus", "assigned"),
    ("shipmentstatus", "picked_up"),
    ("shipmentstatus", "in_transit"),
    ("shipmentstatus", "delivered"),
    ("shipmentstatus", "delayed"),
    ("shipmentstatus", "cancelled"),
    ("subscriptionstatus", "active"),
    ("subscriptionstatus", "cancelled"),
    ("subscriptionstatus", "past_due"),
    ("subscriptionstatus", "expired"),
    ("subscriptionstatus", "trialing"),
]

# (table, column, pg_type, {UPPER: lower})
_ENUM_DATA_MAPS: list[tuple[str, str, str, dict[str, str]]] = [
    (
        "users",
        "role",
        "userrole",
        {
            "SUPER_ADMIN": "super_admin",
            "ADMIN": "admin",
            "LOGISTICS_MANAGER": "logistics_manager",
            "MANUFACTURER": "manufacturer",
            "DRIVER": "driver",
            "CUSTOMER": "customer",
            "PLATFORM_ADMIN": "platform_admin",
            "ORG_ADMIN": "org_admin",
            "WAREHOUSE_STAFF": "warehouse_staff",
        },
    ),
    (
        "tenants",
        "plan",
        "billingplan",
        {
            "FREE": "free",
            "STARTER": "starter",
            "PRO": "pro",
            "BUSINESS": "business",
            "ENTERPRISE": "enterprise",
        },
    ),
    (
        "shipments",
        "status",
        "shipmentstatus",
        {
            "CREATED": "created",
            "ASSIGNED": "assigned",
            "PICKED_UP": "picked_up",
            "IN_TRANSIT": "in_transit",
            "DELIVERED": "delivered",
            "DELAYED": "delayed",
            "CANCELLED": "cancelled",
        },
    ),
    (
        "tracking_events",
        "status",
        "shipmentstatus",
        {
            "CREATED": "created",
            "ASSIGNED": "assigned",
            "PICKED_UP": "picked_up",
            "IN_TRANSIT": "in_transit",
            "DELIVERED": "delivered",
            "DELAYED": "delayed",
            "CANCELLED": "cancelled",
        },
    ),
    (
        "shipment_status_history",
        "old_status",
        "shipmentstatus",
        {
            "CREATED": "created",
            "ASSIGNED": "assigned",
            "PICKED_UP": "picked_up",
            "IN_TRANSIT": "in_transit",
            "DELIVERED": "delivered",
            "DELAYED": "delayed",
            "CANCELLED": "cancelled",
        },
    ),
    (
        "shipment_status_history",
        "new_status",
        "shipmentstatus",
        {
            "CREATED": "created",
            "ASSIGNED": "assigned",
            "PICKED_UP": "picked_up",
            "IN_TRANSIT": "in_transit",
            "DELIVERED": "delivered",
            "DELAYED": "delayed",
            "CANCELLED": "cancelled",
        },
    ),
    (
        "billing_plans",
        "plan_type",
        "billingplan",
        {
            "FREE": "free",
            "STARTER": "starter",
            "PRO": "pro",
            "BUSINESS": "business",
            "ENTERPRISE": "enterprise",
        },
    ),
    (
        "subscriptions",
        "status",
        "subscriptionstatus",
        {
            "ACTIVE": "active",
            "CANCELLED": "cancelled",
            "PAST_DUE": "past_due",
            "EXPIRED": "expired",
            "TRIALING": "trialing",
        },
    ),
]


def _add_enum_label(bind, typ: str, value: str) -> None:
    bind.execute(sa.text(f"ALTER TYPE {typ} ADD VALUE IF NOT EXISTS '{value}'"))


def upgrade() -> None:
    bind = op.get_bind()

    # PostgreSQL requires new enum labels to be committed before use in UPDATE.
    with op.get_context().autocommit_block():
        for typ, label in _ENUM_LABELS:
            try:
                _add_enum_label(bind, typ, label)
            except Exception:
                pass

    for table, column, pg_type, mapping in _ENUM_DATA_MAPS:
        for old, new in mapping.items():
            bind.execute(
                sa.text(
                    f"""
                    UPDATE {table}
                    SET {column} = CAST(:new_val AS {pg_type})
                    WHERE {column}::text = :old_val
                    """
                ),
                {"old_val": old, "new_val": new},
            )


def downgrade() -> None:
    bind = op.get_bind()
    for table, column, pg_type, mapping in _ENUM_DATA_MAPS:
        for old, new in mapping.items():
            bind.execute(
                sa.text(
                    f"""
                    UPDATE {table}
                    SET {column} = CAST(:old_val AS {pg_type})
                    WHERE {column}::text = :new_val
                    """
                ),
                {"old_val": old, "new_val": new},
            )

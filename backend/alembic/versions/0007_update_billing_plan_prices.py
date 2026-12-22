"""Align billing_plans prices and limits with frontend USD pricing.

Revision ID: 0007
Revises: 0006
"""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def _update_plans(where_sql: str, params: dict) -> None:
    """Update billing_plans when expected columns exist (idempotent)."""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table("billing_plans"):
        return
    columns = {c["name"] for c in insp.get_columns("billing_plans")}
    sets = []
    for key in (
        "price_monthly",
        "price_yearly",
        "max_shipments",
        "max_users",
        "max_ai_requests",
    ):
        if key in columns and key in params:
            sets.append(f"{key} = :{key}")
    if not sets:
        return
    sql = f"UPDATE billing_plans SET {', '.join(sets)} WHERE {where_sql}"
    bind.execute(sa.text(sql), params)


def upgrade() -> None:
    # Prices in USD dollars (billing_plans.price_*); Stripe checkout uses cents separately.
    # Compare plan_type via ::text so we never cast invalid enum literals — PostgreSQL
    # billingplan labels may be FREE/PRO/ENTERPRISE (SQLAlchemy names) or free/pro/enterprise (values).
    _update_plans(
        "lower(plan_type::text) = 'free'",
        {
            "price_monthly": 0,
            "price_yearly": 0,
            "max_shipments": 100,
            "max_users": 5,
            "max_ai_requests": 10,
        },
    )
    _update_plans(
        "lower(plan_type::text) = 'pro'",
        {
            "price_monthly": 29,
            "price_yearly": 290,
            "max_shipments": 2000,
            "max_users": 25,
            "max_ai_requests": 500,
        },
    )
    _update_plans(
        "lower(plan_type::text) = 'enterprise'",
        {
            "price_monthly": 149,
            "price_yearly": 1490,
            "max_shipments": -1,
            "max_users": -1,
            "max_ai_requests": -1,
        },
    )


def downgrade() -> None:
    _update_plans(
        "lower(plan_type::text) = 'free'",
        {
            "price_monthly": 0,
            "price_yearly": 0,
            "max_shipments": 50,
            "max_users": 3,
            "max_ai_requests": 100,
        },
    )
    _update_plans(
        "lower(plan_type::text) = 'pro'",
        {
            "price_monthly": 49,
            "price_yearly": 470,
            "max_shipments": 1000,
            "max_users": 25,
            "max_ai_requests": 5000,
        },
    )
    _update_plans(
        "lower(plan_type::text) = 'enterprise'",
        {
            "price_monthly": 199,
            "price_yearly": 1900,
            "max_shipments": -1,
            "max_users": -1,
            "max_ai_requests": -1,
        },
    )

"""Shipment customer notification fields.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "shipments",
        sa.Column("notification_email", sa.String(255), nullable=True),
    )
    op.add_column(
        "shipments",
        sa.Column("notification_phone_e164", sa.String(32), nullable=True),
    )
    op.add_column(
        "shipments",
        sa.Column("mobile_notify_preference", sa.String(20), nullable=True),
    )
    op.add_column(
        "shipments",
        sa.Column(
            "notify_on_location_updates",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "shipments",
        sa.Column("last_location_notified_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("shipments", "last_location_notified_at")
    op.drop_column("shipments", "notify_on_location_updates")
    op.drop_column("shipments", "mobile_notify_preference")
    op.drop_column("shipments", "notification_phone_e164")
    op.drop_column("shipments", "notification_email")

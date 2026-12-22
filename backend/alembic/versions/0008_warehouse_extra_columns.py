"""Add country, capacity, notes to warehouses.

Revision ID: 0008
Revises: 0007
"""

from alembic import op
import sqlalchemy as sa


revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "warehouses",
        sa.Column("country", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "warehouses",
        sa.Column("capacity", sa.Integer(), nullable=True),
    )
    op.add_column(
        "warehouses",
        sa.Column("notes", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("warehouses", "notes")
    op.drop_column("warehouses", "capacity")
    op.drop_column("warehouses", "country")

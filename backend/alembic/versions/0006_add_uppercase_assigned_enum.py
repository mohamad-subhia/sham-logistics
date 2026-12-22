"""Add uppercase ASSIGNED label to shipmentstatus enum (idempotent).

PostgreSQL enum labels are case-sensitive: "assigned" and "ASSIGNED" are different
values. Revision 0005 was later updated to add both labels, but databases that had
already applied 0005 will not re-run it—this migration ensures those environments
receive the uppercase label safely without dropping or recreating the type.

Revision ID: 0006
Revises: 0005
"""

from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL 15+ supports IF NOT EXISTS for ADD VALUE (idempotent).
    op.execute(sa.text("ALTER TYPE shipmentstatus ADD VALUE IF NOT EXISTS 'ASSIGNED'"))


def downgrade() -> None:
    # PostgreSQL does not support DROP VALUE for enum labels in a simple, safe way;
    # removing 'ASSIGNED' would require recreating the enum and altering columns.
    # Intentionally unsupported here.
    pass

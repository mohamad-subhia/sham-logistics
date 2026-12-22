"""Phase 12: add expanded RBAC role labels to userrole enum."""

from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

_NEW_USER_ROLES = (
    "warehouse_manager",
    "dispatch_manager",
    "dispatcher",
    "sales_manager",
    "sales_agent",
)


def _add_enum_label(bind, typ: str, value: str) -> None:
    bind.execute(sa.text(f"ALTER TYPE {typ} ADD VALUE IF NOT EXISTS '{value}'"))


def upgrade() -> None:
    bind = op.get_bind()
    with op.get_context().autocommit_block():
        for label in _NEW_USER_ROLES:
            try:
                _add_enum_label(bind, "userrole", label)
            except Exception:
                pass


def downgrade() -> None:
    # PostgreSQL cannot remove enum labels safely; no-op downgrade.
    pass

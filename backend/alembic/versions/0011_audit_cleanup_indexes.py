"""Phase 11.1: Remove duplicate audit_logs index after actor_user_id rename.

Revision ID: 0011
Revises: 0010

0001 create_all / 0010 rename left ``ix_audit_logs_user_id`` on the old column name
while ``ix_audit_logs_actor_user_id`` indexes ``actor_user_id``. This migration drops
the obsolete index only — no table DDL.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

OBSOLETE_INDEX = "ix_audit_logs_user_id"
ACTOR_INDEX = "ix_audit_logs_actor_user_id"


def _pg_index_exists(bind, name: str) -> bool:
    row = bind.execute(
        sa.text(
            "SELECT 1 FROM pg_indexes "
            "WHERE schemaname = current_schema() AND indexname = :n"
        ),
        {"n": name},
    ).fetchone()
    return row is not None


def _audit_logs_has_actor_column(bind) -> bool:
    insp = inspect(bind)
    if not insp.has_table("audit_logs"):
        return False
    cols = {c["name"] for c in insp.get_columns("audit_logs")}
    return "actor_user_id" in cols


def upgrade() -> None:
    bind = op.get_bind()
    if not _audit_logs_has_actor_column(bind):
        return

    if _pg_index_exists(bind, OBSOLETE_INDEX):
        op.drop_index(OBSOLETE_INDEX, table_name="audit_logs")

    if not _pg_index_exists(bind, ACTOR_INDEX):
        op.create_index(ACTOR_INDEX, "audit_logs", ["actor_user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    if not _audit_logs_has_actor_column(bind):
        return

    if _pg_index_exists(bind, ACTOR_INDEX):
        op.drop_index(ACTOR_INDEX, table_name="audit_logs")

    if not _pg_index_exists(bind, OBSOLETE_INDEX):
        op.create_index(OBSOLETE_INDEX, "audit_logs", ["actor_user_id"])

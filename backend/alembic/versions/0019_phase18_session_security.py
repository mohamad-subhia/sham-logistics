"""Phase 18: session jti + last_seen for refresh rotation and session UI.

Revision ID: 0019
Revises: 0018
"""

from alembic import op
import sqlalchemy as sa

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_sessions",
        sa.Column("token_jti", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "user_sessions",
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_user_sessions_token_jti",
        "user_sessions",
        ["token_jti"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_user_sessions_token_jti", table_name="user_sessions")
    op.drop_column("user_sessions", "last_seen_at")
    op.drop_column("user_sessions", "token_jti")

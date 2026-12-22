"""OAuth provider identity links.

Revision ID: 0009
Revises: 0008
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_social_accounts",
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
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_subject", sa.String(length=255), nullable=False),
        sa.Column("provider_email", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "provider",
            "provider_subject",
            name="uq_social_provider_subject",
        ),
    )
    op.create_index(
        "ix_user_social_accounts_user_id",
        "user_social_accounts",
        ["user_id"],
    )
    op.create_index(
        "ix_user_social_accounts_provider",
        "user_social_accounts",
        ["provider"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_social_accounts_provider", table_name="user_social_accounts")
    op.drop_index("ix_user_social_accounts_user_id", table_name="user_social_accounts")
    op.drop_table("user_social_accounts")

"""Portal recipient users & customer-tenant memberships.

Revision ID: 0004
Revises: 0003
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _column_is_nullable(bind, table: str, column: str) -> bool:
    row = bind.execute(
        sa.text(
            """
            SELECT is_nullable
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = :t
              AND column_name = :c
            """
        ),
        {"t": table, "c": column},
    ).fetchone()
    if not row:
        return False
    return row[0] == "YES"


def _constraint_name_exists(bind, name: str) -> bool:
    r = bind.execute(
        sa.text("SELECT 1 FROM pg_constraint WHERE conname = :n"),
        {"n": name},
    ).fetchone()
    return r is not None


def upgrade() -> None:
    conn = op.get_bind()
    insp = inspect(conn)

    if not _column_is_nullable(conn, "users", "tenant_id"):
        op.alter_column(
            "users",
            "tenant_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=True,
        )

    if not insp.has_table("customer_tenant_memberships"):
        op.create_table(
            "customer_tenant_memberships",
            sa.Column(
                "id",
                postgresql.UUID(as_uuid=True),
                nullable=False,
            ),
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
            sa.Column("portal_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column(
                "tenant_customer_user_id",
                postgresql.UUID(as_uuid=True),
                nullable=False,
            ),
            sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(
                ["portal_user_id"],
                ["users.id"],
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["tenant_customer_user_id"],
                ["users.id"],
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
            sa.UniqueConstraint(
                "portal_user_id",
                "tenant_customer_user_id",
                name="uq_portal_customer_link",
            ),
        )

    insp = inspect(conn)
    if insp.has_table("customer_tenant_memberships"):
        idx_names = {ix["name"] for ix in insp.get_indexes("customer_tenant_memberships")}

        if "ix_customer_tenant_memberships_portal_user_id" not in idx_names:
            op.create_index(
                "ix_customer_tenant_memberships_portal_user_id",
                "customer_tenant_memberships",
                ["portal_user_id"],
                unique=False,
            )
        if "ix_customer_tenant_memberships_tenant_customer_user_id" not in idx_names:
            op.create_index(
                "ix_customer_tenant_memberships_tenant_customer_user_id",
                "customer_tenant_memberships",
                ["tenant_customer_user_id"],
                unique=False,
            )
        if "ix_customer_tenant_memberships_tenant_id" not in idx_names:
            op.create_index(
                "ix_customer_tenant_memberships_tenant_id",
                "customer_tenant_memberships",
                ["tenant_id"],
                unique=False,
            )

        # Table may exist from SQLAlchemy create_all without Alembic named unique constraint
        if not _constraint_name_exists(conn, "uq_portal_customer_link"):
            op.create_unique_constraint(
                "uq_portal_customer_link",
                "customer_tenant_memberships",
                ["portal_user_id", "tenant_customer_user_id"],
            )

    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_users_portal_recipient_email_lower
        ON users (LOWER(TRIM(email)))
        WHERE tenant_id IS NULL;
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_users_portal_recipient_email_lower;")
    op.drop_table("customer_tenant_memberships")
    op.alter_column(
        "users",
        "tenant_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )

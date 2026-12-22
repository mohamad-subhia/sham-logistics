"""Phase 16: onboarding documents and activation workflow."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def _create_enum(bind, name: str, labels: tuple[str, ...]) -> None:
    labels_sql = ", ".join(f"'{label}'" for label in labels)
    bind.execute(sa.text(f"CREATE TYPE {name} AS ENUM ({labels_sql})"))


def upgrade() -> None:
    bind = op.get_bind()
    _create_enum(
        bind,
        "activationstatus",
        (
            "submitted",
            "sales_review",
            "pending_admin",
            "approved",
            "rejected",
        ),
    )
    activation_status = postgresql.ENUM(
        "submitted",
        "sales_review",
        "pending_admin",
        "approved",
        "rejected",
        name="activationstatus",
        create_type=False,
    )

    op.add_column(
        "sales_leads",
        sa.Column("billing_cycle", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "sales_leads",
        sa.Column(
            "activation_status",
            activation_status,
            nullable=True,
        ),
    )
    op.add_column(
        "sales_leads",
        sa.Column("rejection_reason", sa.Text(), nullable=True),
    )

    op.create_table(
        "onboarding_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("lead_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("sales_leads.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("uploaded_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("onboarding_documents")
    op.drop_column("sales_leads", "rejection_reason")
    op.drop_column("sales_leads", "activation_status")
    op.drop_column("sales_leads", "billing_cycle")
    bind = op.get_bind()
    bind.execute(sa.text("DROP TYPE IF EXISTS activationstatus"))

"""add ai analyses table phase20

Revision ID: 0020_ai_analysis_phase20
Revises: 0019_phase18_session_security
Create Date: 2026-05-28 11:20:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0020_ai_analysis_phase20"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("shipment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("analysis_type", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("delay_probability", sa.Float(), nullable=False, server_default="0"),
        sa.Column("anomaly_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("explanation", sa.String(length=2000), nullable=True),
        sa.Column("input_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("factors", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("output_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_analyses_tenant_id"), "ai_analyses", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_ai_analyses_shipment_id"), "ai_analyses", ["shipment_id"], unique=False)
    op.create_index(op.f("ix_ai_analyses_analysis_type"), "ai_analyses", ["analysis_type"], unique=False)
    op.create_index(op.f("ix_ai_analyses_provider"), "ai_analyses", ["provider"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ai_analyses_provider"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_analysis_type"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_shipment_id"), table_name="ai_analyses")
    op.drop_index(op.f("ix_ai_analyses_tenant_id"), table_name="ai_analyses")
    op.drop_table("ai_analyses")

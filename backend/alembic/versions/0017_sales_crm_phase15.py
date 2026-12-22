"""Phase 15: sales CRM tables (inquiries, leads, activity, in-app notifications)."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def _create_enum(bind, name: str, labels: tuple[str, ...]) -> None:
    labels_sql = ", ".join(f"'{label}'" for label in labels)
    bind.execute(sa.text(f"CREATE TYPE {name} AS ENUM ({labels_sql})"))


def upgrade() -> None:
    bind = op.get_bind()

    _create_enum(
        bind,
        "salesinquirytype",
        ("contact_sales", "request_demo", "pricing_inquiry"),
    )
    _create_enum(
        bind,
        "salesinquirystatus",
        ("new", "assigned", "responded", "closed"),
    )
    _create_enum(
        bind,
        "salesleadsource",
        (
            "contact_sales",
            "request_demo",
            "pricing_inquiry",
            "registration",
            "manual",
        ),
    )
    _create_enum(
        bind,
        "salesleadstatus",
        ("new", "contacted", "qualified", "converted", "rejected"),
    )
    _create_enum(
        bind,
        "salesactivitytype",
        (
            "inquiry_received",
            "note_added",
            "status_changed",
            "assigned",
            "email_sent",
            "response_sent",
            "tenant_approved",
            "registration",
        ),
    )

    inquiry_type = postgresql.ENUM(
        "contact_sales",
        "request_demo",
        "pricing_inquiry",
        name="salesinquirytype",
        create_type=False,
    )
    inquiry_status = postgresql.ENUM(
        "new",
        "assigned",
        "responded",
        "closed",
        name="salesinquirystatus",
        create_type=False,
    )
    lead_source = postgresql.ENUM(
        "contact_sales",
        "request_demo",
        "pricing_inquiry",
        "registration",
        "manual",
        name="salesleadsource",
        create_type=False,
    )
    lead_status = postgresql.ENUM(
        "new",
        "contacted",
        "qualified",
        "converted",
        "rejected",
        name="salesleadstatus",
        create_type=False,
    )
    activity_type = postgresql.ENUM(
        "inquiry_received",
        "note_added",
        "status_changed",
        "assigned",
        "email_sent",
        "response_sent",
        "tenant_approved",
        "registration",
        name="salesactivitytype",
        create_type=False,
    )

    op.create_table(
        "sales_contact_inquiries",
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
        sa.Column("owner_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("inquiry_type", inquiry_type, nullable=False),
        sa.Column("status", inquiry_status, nullable=False, server_default="new"),
        sa.Column("contact_name", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("requested_plan", sa.String(length=64), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("lead_source", lead_source, nullable=False),
        sa.Column("assigned_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("lead_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("response_message", sa.Text(), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("responded_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["owner_tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["responded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_sales_contact_inquiries_owner_tenant_id",
        "sales_contact_inquiries",
        ["owner_tenant_id"],
    )
    op.create_index(
        "ix_sales_contact_inquiries_status",
        "sales_contact_inquiries",
        ["status"],
    )
    op.create_index(
        "ix_sales_contact_inquiries_email",
        "sales_contact_inquiries",
        ["email"],
    )

    op.create_table(
        "sales_leads",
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
        sa.Column("owner_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("contact_name", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("requested_plan", sa.String(length=64), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("lead_source", lead_source, nullable=False),
        sa.Column("status", lead_status, nullable=False, server_default="new"),
        sa.Column("assigned_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("registration_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("converted_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("inquiry_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_contacted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["owner_tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_to_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["registration_tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["converted_tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["inquiry_id"],
            ["sales_contact_inquiries.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_leads_owner_tenant_id", "sales_leads", ["owner_tenant_id"])
    op.create_index("ix_sales_leads_status", "sales_leads", ["status"])
    op.create_index("ix_sales_leads_email", "sales_leads", ["email"])
    op.create_index(
        "ix_sales_leads_registration_tenant_id",
        "sales_leads",
        ["registration_tenant_id"],
    )

    op.create_table(
        "sales_activity",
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
        sa.Column("owner_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("activity_type", activity_type, nullable=False),
        sa.Column("lead_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("inquiry_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["owner_tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["lead_id"], ["sales_leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["inquiry_id"],
            ["sales_contact_inquiries.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_activity_owner_tenant_id", "sales_activity", ["owner_tenant_id"])
    op.create_index("ix_sales_activity_lead_id", "sales_activity", ["lead_id"])
    op.create_index("ix_sales_activity_inquiry_id", "sales_activity", ["inquiry_id"])

    op.create_table(
        "sales_lead_notes",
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
        sa.Column("lead_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default="true"),
        sa.ForeignKeyConstraint(["lead_id"], ["sales_leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sales_lead_notes_lead_id", "sales_lead_notes", ["lead_id"])

    op.create_table(
        "sales_in_app_notifications",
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
        sa.Column("owner_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("lead_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("inquiry_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default="false"),
        sa.ForeignKeyConstraint(["owner_tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["lead_id"], ["sales_leads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["inquiry_id"],
            ["sales_contact_inquiries.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_sales_in_app_notifications_user_id",
        "sales_in_app_notifications",
        ["user_id"],
    )

    op.create_foreign_key(
        "fk_sales_contact_inquiries_lead_id",
        "sales_contact_inquiries",
        "sales_leads",
        ["lead_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_sales_contact_inquiries_lead_id",
        "sales_contact_inquiries",
        type_="foreignkey",
    )
    op.drop_index("ix_sales_in_app_notifications_user_id", table_name="sales_in_app_notifications")
    op.drop_table("sales_in_app_notifications")
    op.drop_index("ix_sales_lead_notes_lead_id", table_name="sales_lead_notes")
    op.drop_table("sales_lead_notes")
    op.drop_index("ix_sales_activity_inquiry_id", table_name="sales_activity")
    op.drop_index("ix_sales_activity_lead_id", table_name="sales_activity")
    op.drop_index("ix_sales_activity_owner_tenant_id", table_name="sales_activity")
    op.drop_table("sales_activity")
    op.drop_index("ix_sales_leads_registration_tenant_id", table_name="sales_leads")
    op.drop_index("ix_sales_leads_email", table_name="sales_leads")
    op.drop_index("ix_sales_leads_status", table_name="sales_leads")
    op.drop_index("ix_sales_leads_owner_tenant_id", table_name="sales_leads")
    op.drop_table("sales_leads")
    op.drop_index("ix_sales_contact_inquiries_email", table_name="sales_contact_inquiries")
    op.drop_index("ix_sales_contact_inquiries_status", table_name="sales_contact_inquiries")
    op.drop_index("ix_sales_contact_inquiries_owner_tenant_id", table_name="sales_contact_inquiries")
    op.drop_table("sales_contact_inquiries")

    bind = op.get_bind()
    bind.execute(sa.text("DROP TYPE IF EXISTS salesactivitytype"))
    bind.execute(sa.text("DROP TYPE IF EXISTS salesleadstatus"))
    bind.execute(sa.text("DROP TYPE IF EXISTS salesleadsource"))
    bind.execute(sa.text("DROP TYPE IF EXISTS salesinquirystatus"))
    bind.execute(sa.text("DROP TYPE IF EXISTS salesinquirytype"))

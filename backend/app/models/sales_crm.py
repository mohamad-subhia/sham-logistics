"""Sales CRM entities (Phase 15)."""

from __future__ import annotations

import enum

from sqlalchemy import Column, String, Text, ForeignKey, DateTime, Boolean
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum
from app.models.onboarding import ActivationStatus


class SalesInquiryType(str, enum.Enum):
    CONTACT_SALES = "contact_sales"
    REQUEST_DEMO = "request_demo"
    PRICING_INQUIRY = "pricing_inquiry"


class SalesInquiryStatus(str, enum.Enum):
    NEW = "new"
    ASSIGNED = "assigned"
    RESPONDED = "responded"
    CLOSED = "closed"


class SalesLeadSource(str, enum.Enum):
    CONTACT_SALES = "contact_sales"
    REQUEST_DEMO = "request_demo"
    PRICING_INQUIRY = "pricing_inquiry"
    REGISTRATION = "registration"
    MANUAL = "manual"


class SalesLeadStatus(str, enum.Enum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    REJECTED = "rejected"


class SalesActivityType(str, enum.Enum):
    INQUIRY_RECEIVED = "inquiry_received"
    NOTE_ADDED = "note_added"
    STATUS_CHANGED = "status_changed"
    ASSIGNED = "assigned"
    EMAIL_SENT = "email_sent"
    RESPONSE_SENT = "response_sent"
    TENANT_APPROVED = "tenant_approved"
    REGISTRATION = "registration"


class SalesContactInquiry(BaseModel):
    __tablename__ = "sales_contact_inquiries"

    owner_tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    inquiry_type = Column(
        lowercase_pg_enum(SalesInquiryType, "salesinquirytype"),
        nullable=False,
    )
    status = Column(
        lowercase_pg_enum(SalesInquiryStatus, "salesinquirystatus"),
        default=SalesInquiryStatus.NEW,
        nullable=False,
        index=True,
    )
    contact_name = Column(String(255), nullable=False)
    company_name = Column(String(255), nullable=True)
    phone = Column(String(32), nullable=True)
    email = Column(String(255), nullable=False, index=True)
    requested_plan = Column(String(64), nullable=True)
    message = Column(Text, nullable=False)
    lead_source = Column(
        lowercase_pg_enum(SalesLeadSource, "salesleadsource"),
        nullable=False,
    )
    assigned_to_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    lead_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_leads.id", ondelete="SET NULL"),
        nullable=True,
    )
    response_message = Column(Text, nullable=True)
    responded_at = Column(DateTime(timezone=True), nullable=True)
    responded_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    metadata_json = Column("metadata", JSONB, nullable=True)

    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    lead = relationship("SalesLead", foreign_keys=[lead_id])


class SalesLead(BaseModel):
    __tablename__ = "sales_leads"

    owner_tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    contact_name = Column(String(255), nullable=False)
    company_name = Column(String(255), nullable=True)
    phone = Column(String(32), nullable=True)
    email = Column(String(255), nullable=False, index=True)
    requested_plan = Column(String(64), nullable=True)
    billing_cycle = Column(String(16), nullable=True)
    activation_status = Column(
        lowercase_pg_enum(ActivationStatus, "activationstatus"),
        nullable=True,
    )
    rejection_reason = Column(Text, nullable=True)
    message = Column(Text, nullable=True)
    lead_source = Column(
        lowercase_pg_enum(SalesLeadSource, "salesleadsource"),
        nullable=False,
    )
    status = Column(
        lowercase_pg_enum(SalesLeadStatus, "salesleadstatus"),
        default=SalesLeadStatus.NEW,
        nullable=False,
        index=True,
    )
    assigned_to_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    registration_tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    converted_tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
    )
    inquiry_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_contact_inquiries.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at = Column(DateTime(timezone=True), nullable=True)
    approved_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_contacted_at = Column(DateTime(timezone=True), nullable=True)

    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    linked_inquiry = relationship(
        "SalesContactInquiry",
        foreign_keys=[inquiry_id],
    )
    notes = relationship("SalesLeadNote", back_populates="lead", cascade="all, delete-orphan")
    activities = relationship("SalesActivity", back_populates="lead", cascade="all, delete-orphan")


class SalesLeadNote(BaseModel):
    __tablename__ = "sales_lead_notes"

    lead_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_leads.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    body = Column(Text, nullable=False)
    is_internal = Column(Boolean, default=True, nullable=False)

    lead = relationship("SalesLead", back_populates="notes")
    author = relationship("User", foreign_keys=[author_user_id])


class SalesActivity(BaseModel):
    __tablename__ = "sales_activity"

    owner_tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    activity_type = Column(
        lowercase_pg_enum(SalesActivityType, "salesactivitytype"),
        nullable=False,
    )
    lead_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_leads.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    inquiry_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_contact_inquiries.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    actor_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    details = Column(JSONB, nullable=True)

    lead = relationship("SalesLead", back_populates="activities")
    actor = relationship("User", foreign_keys=[actor_user_id])


class SalesInAppNotification(BaseModel):
    __tablename__ = "sales_in_app_notifications"

    owner_tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lead_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_leads.id", ondelete="CASCADE"),
        nullable=True,
    )
    inquiry_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_contact_inquiries.id", ondelete="CASCADE"),
        nullable=True,
    )
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)

    user = relationship("User", foreign_keys=[user_id])

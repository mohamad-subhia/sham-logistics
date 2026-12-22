"""Onboarding documents and activation workflow (Phase 16)."""

from __future__ import annotations

import enum

from sqlalchemy import Column, String, ForeignKey, Integer, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum


class ActivationStatus(str, enum.Enum):
    SUBMITTED = "submitted"
    SALES_REVIEW = "sales_review"
    PENDING_ADMIN = "pending_admin"
    APPROVED = "approved"
    REJECTED = "rejected"


class OnboardingDocument(BaseModel):
    __tablename__ = "onboarding_documents"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lead_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sales_leads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    uploaded_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    file_name = Column(String(255), nullable=False)
    content_type = Column(String(128), nullable=True)
    file_size = Column(Integer, default=0, nullable=False)
    storage_key = Column(String(512), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    tenant = relationship("Tenant", foreign_keys=[tenant_id])
    lead = relationship("SalesLead", foreign_keys=[lead_id])

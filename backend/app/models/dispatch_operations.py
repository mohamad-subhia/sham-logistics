"""Dispatch operational entities (Phase 14)."""

from __future__ import annotations

import enum

from sqlalchemy import Column, String, Text, ForeignKey, DateTime, Boolean
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum


class DispatchEscalationStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CANCELLED = "cancelled"


class DispatchEscalationPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class DispatchActivityType(str, enum.Enum):
    NOTE_ADDED = "note_added"
    BULK_ASSIGN = "bulk_assign"
    REASSIGN = "reassign"
    ESCALATION_CREATED = "escalation_created"
    ESCALATION_UPDATED = "escalation_updated"
    DELAY_HANDLED = "delay_handled"
    OVERRIDE_ASSIGNMENT = "override_assignment"


class DispatchNote(BaseModel):
    __tablename__ = "dispatch_notes"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    body = Column(Text, nullable=False)
    is_internal = Column(Boolean, default=True, nullable=False)

    shipment = relationship("Shipment", foreign_keys=[shipment_id])
    author = relationship("User", foreign_keys=[author_user_id])


class DispatchEscalation(BaseModel):
    __tablename__ = "dispatch_escalations"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_to_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    priority = Column(
        lowercase_pg_enum(DispatchEscalationPriority, "dispatchescalationpriority"),
        default=DispatchEscalationPriority.MEDIUM,
        nullable=False,
    )
    status = Column(
        lowercase_pg_enum(DispatchEscalationStatus, "dispatchescalationstatus"),
        default=DispatchEscalationStatus.OPEN,
        nullable=False,
        index=True,
    )
    reason = Column(Text, nullable=False)
    resolution_notes = Column(Text, nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolved_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    shipment = relationship("Shipment", foreign_keys=[shipment_id])
    created_by = relationship("User", foreign_keys=[created_by_user_id])
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    resolved_by = relationship("User", foreign_keys=[resolved_by_user_id])


class DispatchActivity(BaseModel):
    __tablename__ = "dispatch_activity"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    activity_type = Column(
        lowercase_pg_enum(DispatchActivityType, "dispatchactivitytype"),
        nullable=False,
        index=True,
    )
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    details = Column(JSONB, nullable=True)

    shipment = relationship("Shipment", foreign_keys=[shipment_id])
    actor = relationship("User", foreign_keys=[actor_user_id])

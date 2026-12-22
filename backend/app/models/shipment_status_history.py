"""Shipment status change audit trail."""

from sqlalchemy import Column, Text, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum
from app.models.shipment import ShipmentStatus


class ShipmentStatusHistory(BaseModel):
    __tablename__ = "shipment_status_history"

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
    old_status = Column(lowercase_pg_enum(ShipmentStatus, "shipmentstatus"), nullable=True)
    new_status = Column(
        lowercase_pg_enum(ShipmentStatus, "shipmentstatus"),
        nullable=False,
    )
    reason = Column(Text, nullable=True)
    changed_by = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    changed_at = Column(DateTime(timezone=True), nullable=False)
    event_metadata = Column("metadata", JSONB, nullable=True)

    tenant = relationship("Tenant", back_populates="shipment_status_history_entries")
    shipment = relationship("Shipment", back_populates="status_history")
    changer = relationship("User", foreign_keys=[changed_by])

from sqlalchemy import Column, String, Float, ForeignKey, Text, DateTime
from sqlalchemy.dialects.postgresql import UUID, JSON, JSONB
from sqlalchemy.orm import relationship
from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum
from app.models.shipment import ShipmentStatus


class TrackingEvent(BaseModel):
    """Tracking event model for shipment location history."""
    __tablename__ = "tracking_events"

    shipment_id = Column(UUID(as_uuid=True), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    driver_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(
        lowercase_pg_enum(ShipmentStatus, "shipmentstatus"),
        nullable=False,
        index=True,
    )

    location = Column(JSON, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)

    speed = Column(Float, nullable=True)
    heading = Column(Float, nullable=True)
    altitude = Column(Float, nullable=True)

    notes = Column(Text, nullable=True)
    event_type = Column(String(100), nullable=False)
    source = Column(String(50), nullable=False, default="GPS")
    event_time = Column(DateTime(timezone=True), nullable=False)
    event_metadata = Column("metadata", JSONB, nullable=True)

    shipment = relationship("Shipment", back_populates="tracking_events")
    tenant = relationship("Tenant", back_populates="tracking_events")
    driver = relationship("User", foreign_keys=[driver_id])

    def __repr__(self) -> str:
        return f"<TrackingEvent id={self.id} shipment={self.shipment_id} status={self.status}>"

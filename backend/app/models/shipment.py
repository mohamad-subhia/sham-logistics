from sqlalchemy import Column, String, Float, Integer, ForeignKey, Text, DateTime, Boolean, Numeric
from sqlalchemy.dialects.postgresql import UUID, JSON, JSONB
from sqlalchemy.orm import relationship
import enum
from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum


class ShipmentStatus(str, enum.Enum):
    """Shipment status enumeration."""
    CREATED = "created"
    ASSIGNED = "assigned"
    PICKED_UP = "picked_up"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    DELAYED = "delayed"
    CANCELLED = "cancelled"


class Shipment(BaseModel):
    """Shipment model for logistics tracking."""
    __tablename__ = "shipments"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    warehouse_id = Column(UUID(as_uuid=True), ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True, index=True)
    tracking_number = Column(String(50), nullable=False, index=True, unique=True)
    status = Column(
        lowercase_pg_enum(ShipmentStatus, "shipmentstatus"),
        default=ShipmentStatus.CREATED,
        nullable=False,
        index=True,
    )

    # Location information (JSON retained for backwards compatibility)
    origin = Column(JSON, nullable=False)
    destination = Column(JSON, nullable=False)
    current_location = Column(JSON, nullable=True)

    origin_address = Column(Text, nullable=True)
    destination_address = Column(Text, nullable=True)
    origin_latitude = Column(Numeric(10, 7), nullable=True)
    origin_longitude = Column(Numeric(10, 7), nullable=True)
    destination_latitude = Column(Numeric(10, 7), nullable=True)
    destination_longitude = Column(Numeric(10, 7), nullable=True)
    current_latitude = Column(Numeric(10, 7), nullable=True)
    current_longitude = Column(Numeric(10, 7), nullable=True)

    driver_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Timing
    estimated_delivery = Column(DateTime(timezone=True), nullable=False)
    expected_delivery_at = Column(DateTime(timezone=True), nullable=True)
    actual_delivery = Column(DateTime(timezone=True), nullable=True)
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    pickup_time = Column(DateTime(timezone=True), nullable=True)

    # AI predictions
    ai_risk_score = Column(Float, default=0.0, nullable=False)
    ai_delay_probability = Column(Float, default=0.0, nullable=False)
    ai_risk_factors = Column(JSONB, nullable=True)

    # Shipment details
    weight_kg = Column(Float, nullable=False)
    dimensions = Column(JSON, nullable=True)
    description = Column(Text, nullable=False)
    package_type = Column(String(100), nullable=False)

    # Pricing
    base_price = Column(Float, nullable=False)
    total_price = Column(Float, nullable=False)
    currency = Column(String(3), default="USD", nullable=False)

    notes = Column(Text, nullable=True)
    is_urgent = Column(Boolean, default=False, nullable=False)

    notification_email = Column(String(255), nullable=True)
    notification_phone_e164 = Column(String(32), nullable=True)
    mobile_notify_preference = Column(String(20), nullable=True)
    notify_on_location_updates = Column(Boolean, default=True, nullable=False)
    last_location_notified_at = Column(DateTime(timezone=True), nullable=True)

    deleted_at = Column(DateTime(timezone=True), nullable=True)

    tenant = relationship("Tenant", back_populates="shipments")
    warehouse = relationship("Warehouse", back_populates="shipments")
    driver = relationship("User", foreign_keys=[driver_id], primaryjoin="Shipment.driver_id == User.id")
    customer = relationship("User", foreign_keys=[customer_id], primaryjoin="Shipment.customer_id == User.id")
    creator = relationship("User", foreign_keys=[created_by], primaryjoin="Shipment.created_by == User.id")
    updater = relationship("User", foreign_keys=[updated_by], primaryjoin="Shipment.updated_by == User.id")
    tracking_events = relationship("TrackingEvent", back_populates="shipment", cascade="all, delete-orphan")
    status_history = relationship(
        "ShipmentStatusHistory",
        back_populates="shipment",
        cascade="all, delete-orphan",
    )
    change_logs = relationship(
        "ShipmentChangeLog",
        back_populates="shipment",
        cascade="all, delete-orphan",
    )
    notifications = relationship("Notification", back_populates="shipment")

    def __repr__(self) -> str:
        return f"<Shipment id={self.id} tracking={self.tracking_number} status={self.status}>"

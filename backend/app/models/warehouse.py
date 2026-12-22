"""Warehouse model (tenant-scoped)."""

from sqlalchemy import Column, String, Boolean, ForeignKey, DateTime, Numeric, Text, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.models.base import BaseModel


class Warehouse(BaseModel):
    __tablename__ = "warehouses"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = Column(String(255), nullable=False)
    address = Column(String(500), nullable=True)
    city = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)
    latitude = Column(Numeric(10, 7), nullable=True)
    longitude = Column(Numeric(10, 7), nullable=True)
    capacity = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    tenant = relationship("Tenant", back_populates="warehouses")
    shipments = relationship("Shipment", back_populates="warehouse")
    tasks = relationship(
        "WarehouseTask",
        back_populates="warehouse",
        cascade="all, delete-orphan",
    )
    activities = relationship(
        "WarehouseActivity",
        back_populates="warehouse",
        cascade="all, delete-orphan",
    )

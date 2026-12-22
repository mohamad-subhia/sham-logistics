"""Warehouse operational entities (Phase 13)."""

from __future__ import annotations

import enum

from sqlalchemy import Column, String, Text, ForeignKey, DateTime, Integer
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum


class WarehouseTaskType(str, enum.Enum):
    RECEIVE = "receive"
    MOVE_TO_STORAGE = "move_to_storage"
    PREPARE_DISPATCH = "prepare_dispatch"
    LOAD_VEHICLE = "load_vehicle"
    SCAN_VERIFY = "scan_verify"
    TRANSFER = "transfer"


class WarehouseTaskStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class WarehouseTransferStatus(str, enum.Enum):
    PENDING = "pending"
    IN_TRANSIT = "in_transit"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class WarehouseActivityType(str, enum.Enum):
    RECEIVE = "receive"
    MOVE_TO_STORAGE = "move_to_storage"
    PREPARE_DISPATCH = "prepare_dispatch"
    LOAD_VEHICLE = "load_vehicle"
    TRANSFER = "transfer"
    SCAN = "scan"
    VERIFY = "verify"


class WarehouseTask(BaseModel):
    __tablename__ = "warehouse_tasks"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    warehouse_id = Column(
        UUID(as_uuid=True),
        ForeignKey("warehouses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    task_type = Column(
        lowercase_pg_enum(WarehouseTaskType, "warehousetasktype"),
        nullable=False,
        index=True,
    )
    status = Column(
        lowercase_pg_enum(WarehouseTaskStatus, "warehousetaskstatus"),
        default=WarehouseTaskStatus.PENDING,
        nullable=False,
        index=True,
    )
    priority = Column(Integer, default=0, nullable=False)
    title = Column(String(255), nullable=False)
    notes = Column(Text, nullable=True)
    assigned_to_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    due_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    metadata_json = Column("metadata", JSONB, nullable=True)

    warehouse = relationship("Warehouse", back_populates="tasks")
    shipment = relationship("Shipment", foreign_keys=[shipment_id])
    assigned_to = relationship("User", foreign_keys=[assigned_to_user_id])
    created_by = relationship("User", foreign_keys=[created_by_user_id])


class WarehouseTransfer(BaseModel):
    __tablename__ = "warehouse_transfers"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_warehouse_id = Column(
        UUID(as_uuid=True),
        ForeignKey("warehouses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    destination_warehouse_id = Column(
        UUID(as_uuid=True),
        ForeignKey("warehouses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status = Column(
        lowercase_pg_enum(WarehouseTransferStatus, "warehousetransferstatus"),
        default=WarehouseTransferStatus.PENDING,
        nullable=False,
        index=True,
    )
    initiated_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    completed_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes = Column(Text, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    source_warehouse = relationship("Warehouse", foreign_keys=[source_warehouse_id])
    destination_warehouse = relationship("Warehouse", foreign_keys=[destination_warehouse_id])
    shipment = relationship("Shipment", foreign_keys=[shipment_id])


class WarehouseActivity(BaseModel):
    __tablename__ = "warehouse_activity"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    warehouse_id = Column(
        UUID(as_uuid=True),
        ForeignKey("warehouses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    activity_type = Column(
        lowercase_pg_enum(WarehouseActivityType, "warehouseactivitytype"),
        nullable=False,
        index=True,
    )
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    task_id = Column(
        UUID(as_uuid=True),
        ForeignKey("warehouse_tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    transfer_id = Column(
        UUID(as_uuid=True),
        ForeignKey("warehouse_transfers.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    scan_code = Column(String(100), nullable=True, index=True)
    details = Column(JSONB, nullable=True)

    warehouse = relationship("Warehouse", back_populates="activities")
    shipment = relationship("Shipment", foreign_keys=[shipment_id])
    actor = relationship("User", foreign_keys=[actor_user_id])

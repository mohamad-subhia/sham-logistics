"""Warehouse operations API schemas (Phase 13)."""

from __future__ import annotations

from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.warehouse_operations import WarehouseTaskStatus, WarehouseTaskType


class WarehouseTaskCreate(BaseModel):
    warehouse_id: UUID
    task_type: WarehouseTaskType
    title: str = Field(..., min_length=1, max_length=255)
    shipment_id: Optional[UUID] = None
    assigned_to_user_id: Optional[UUID] = None
    notes: Optional[str] = Field(None, max_length=2000)
    priority: int = Field(0, ge=0, le=10)


class WarehouseTaskStatusUpdate(BaseModel):
    status: WarehouseTaskStatus


class ShipmentOperationRequest(BaseModel):
    warehouse_id: UUID
    shipment_id: UUID
    notes: Optional[str] = Field(None, max_length=2000)
    location_code: Optional[str] = Field(None, max_length=100)
    vehicle_id: Optional[str] = Field(None, max_length=100)


class WarehouseTransferCreate(BaseModel):
    source_warehouse_id: UUID
    destination_warehouse_id: UUID
    shipment_id: UUID
    notes: Optional[str] = Field(None, max_length=2000)


class ScanLookupRequest(BaseModel):
    tracking_number: str = Field(..., min_length=3, max_length=100)
    warehouse_id: Optional[UUID] = None


class ScanVerifyRequest(BaseModel):
    warehouse_id: UUID
    tracking_number: str = Field(..., min_length=3, max_length=100)


class WarehouseTaskResponse(BaseModel):
    id: str
    warehouse_id: str
    shipment_id: Optional[str] = None
    task_type: str
    status: str
    priority: int
    title: str
    notes: Optional[str] = None
    assigned_to_user_id: Optional[str] = None
    due_at: Optional[str] = None
    completed_at: Optional[str] = None
    created_at: str


class WarehouseTaskListResponse(BaseModel):
    items: List[WarehouseTaskResponse]
    total: int


class ManagerDashboardResponse(BaseModel):
    inbound_shipments: int
    outbound_shipments: int
    delayed_shipments: int
    total_shipments: int
    capacity_used: int
    capacity_total: int
    assigned_staff: int
    pending_tasks: int
    warehouses: List[dict[str, Any]]
    alerts: List[dict[str, Any]]


class StaffDashboardResponse(BaseModel):
    assigned_tasks: List[dict[str, Any]]
    task_count: int


class WarehouseAnalyticsResponse(BaseModel):
    warehouse_id: str
    name: str
    inbound: int
    outbound: int
    delayed: int
    total: int
    capacity: int
    utilization_pct: Optional[float] = None
    activity_count: int

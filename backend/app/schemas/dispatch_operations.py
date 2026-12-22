"""Dispatch operations API schemas (Phase 14)."""

from __future__ import annotations

from typing import Any, List, Optional
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.dispatch_operations import (
    DispatchEscalationPriority,
    DispatchEscalationStatus,
)


class DispatchNoteCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    is_internal: bool = True


class DispatchNoteResponse(BaseModel):
    id: str
    shipment_id: str
    author_user_id: Optional[str] = None
    body: str
    is_internal: bool
    created_at: str


class DispatchNoteListResponse(BaseModel):
    items: List[DispatchNoteResponse]
    total: int


class BulkAssignItem(BaseModel):
    shipment_id: UUID
    driver_id: UUID


class BulkAssignRequest(BaseModel):
    assignments: List[BulkAssignItem] = Field(..., min_length=1, max_length=50)


class BulkAssignResultItem(BaseModel):
    shipment_id: str
    driver_id: str
    success: bool
    error: Optional[str] = None


class BulkAssignResponse(BaseModel):
    results: List[BulkAssignResultItem]
    succeeded: int
    failed: int


class ReassignRequest(BaseModel):
    driver_id: UUID
    note: Optional[str] = Field(None, max_length=2000)


class EscalationCreate(BaseModel):
    shipment_id: UUID
    reason: str = Field(..., min_length=3, max_length=2000)
    priority: DispatchEscalationPriority = DispatchEscalationPriority.MEDIUM
    assigned_to_user_id: Optional[UUID] = None


class EscalationUpdate(BaseModel):
    status: Optional[DispatchEscalationStatus] = None
    priority: Optional[DispatchEscalationPriority] = None
    assigned_to_user_id: Optional[UUID] = None
    resolution_notes: Optional[str] = Field(None, max_length=4000)


class EscalationResponse(BaseModel):
    id: str
    shipment_id: str
    tracking_number: Optional[str] = None
    status: str
    priority: str
    reason: str
    resolution_notes: Optional[str] = None
    created_by_user_id: Optional[str] = None
    assigned_to_user_id: Optional[str] = None
    resolved_at: Optional[str] = None
    created_at: str


class EscalationListResponse(BaseModel):
    items: List[EscalationResponse]
    total: int


class HandleDelayRequest(BaseModel):
    action: str = Field(..., pattern="^(note|reassign|escalate|resolve|retry)$")
    note: Optional[str] = Field(None, max_length=2000)
    driver_id: Optional[UUID] = None
    escalation_reason: Optional[str] = Field(None, max_length=2000)


class OverrideAssignmentRequest(BaseModel):
    shipment_id: UUID
    driver_id: UUID
    reason: Optional[str] = Field(None, max_length=2000)


class QueueItemResponse(BaseModel):
    id: str
    tracking_number: str
    status: str
    description: str
    is_urgent: bool
    driver_id: Optional[str] = None
    estimated_delivery: str
    ai_delay_probability: float
    created_at: str


class QueueResponse(BaseModel):
    items: List[QueueItemResponse]
    total: int


class ActiveDriverResponse(BaseModel):
    id: str
    full_name: str
    email: str
    active_shipments: int
    is_available: bool
    location: Optional[dict[str, float]] = None
    shipment_ids: List[str]


class ActiveDriversResponse(BaseModel):
    drivers: List[ActiveDriverResponse]
    total: int


class RouteConflictResponse(BaseModel):
    driver_id: str
    driver_name: str
    conflict_type: str
    shipment_count: int
    shipment_ids: List[str]
    severity: str


class RouteConflictsResponse(BaseModel):
    conflicts: List[RouteConflictResponse]
    total: int


class DispatcherDashboardResponse(BaseModel):
    active_drivers: int
    delayed_shipments: int
    ai_risk_shipments: int
    queue_size: int
    route_conflicts: int
    open_escalations: int
    queue_preview: List[dict[str, Any]]
    delayed_preview: List[dict[str, Any]]
    ai_risk_preview: List[dict[str, Any]]


class DispatchManagerDashboardResponse(BaseModel):
    dispatcher_count: int
    active_dispatchers: int
    open_escalations: int
    queue_size: int
    assignments_today: int
    on_time_rate: float
    kpis: dict[str, Any]
    dispatchers: List[dict[str, Any]]
    escalations: List[dict[str, Any]]


class DispatchActivityResponse(BaseModel):
    id: str
    activity_type: str
    shipment_id: Optional[str] = None
    actor_user_id: Optional[str] = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class DispatchActivityListResponse(BaseModel):
    items: List[DispatchActivityResponse]
    total: int


class DispatchShipmentUpdate(BaseModel):
    description: Optional[str] = Field(None, min_length=1, max_length=500)
    package_type: Optional[str] = Field(None, min_length=1, max_length=100)
    weight_kg: Optional[float] = Field(None, gt=0, le=1000000)
    base_price: Optional[float] = Field(None, ge=0)
    total_price: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = Field(None, max_length=1000)
    is_urgent: Optional[bool] = None
    estimated_delivery: Optional[datetime] = None
    driver_id: Optional[UUID] = None
    warehouse_id: Optional[UUID] = None
    notification_email: Optional[str] = Field(None, max_length=255)
    notification_phone_e164: Optional[str] = Field(None, max_length=32)
    mobile_notify_preference: Optional[str] = Field(None, max_length=20)
    notify_on_location_updates: Optional[bool] = None

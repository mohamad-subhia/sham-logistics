"""Pydantic schemas for audit and shipment history APIs."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class AuditLogEntry(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    actor_user_id: Optional[str] = None
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    old_values: Optional[dict[str, Any]] = None
    new_values: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: str


class AuditLogListResponse(BaseModel):
    items: list[AuditLogEntry]
    total: int
    skip: int
    limit: int


class EntityActivityEntry(BaseModel):
    id: str
    tenant_id: Optional[str] = None
    actor_user_id: Optional[str] = None
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None
    entity_type: str
    entity_id: Optional[str] = None
    action: str
    old_values: Optional[dict[str, Any]] = None
    new_values: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: str


class EntityActivityListResponse(BaseModel):
    items: list[EntityActivityEntry]
    total: int
    skip: int
    limit: int


class ShipmentTimelineEvent(BaseModel):
    id: str
    source: str
    event_type: str
    action: str
    occurred_at: str
    actor_user_id: Optional[str] = None
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None
    field_name: Optional[str] = None
    old_values: Optional[dict[str, Any]] = None
    new_values: Optional[dict[str, Any]] = None


class ShipmentTimelineResponse(BaseModel):
    shipment_id: str
    events: list[ShipmentTimelineEvent]
    total: int = Field(description="Number of events in this response")

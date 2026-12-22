"""Platform operator alert feed for super-admin notification bell."""

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

AlertSeverity = Literal["info", "warning", "danger"]
AlertCategory = Literal[
    "high_risk_shipment",
    "failed_notification",
    "registration_lead",
    "tenant_activation",
    "urgent_shipment",
]

AlertAction = Literal[
    "open_shipment_intel",
    "review_registration",
    "approve_tenant",
    "review_failed_delivery",
    "monitor_urgent_fleet",
]


class PlatformAlertItem(BaseModel):
    id: str
    category: AlertCategory
    severity: AlertSeverity
    action: AlertAction
    title: str
    message: str
    href: str
    tenant_id: Optional[UUID] = None
    tenant_name: Optional[str] = None
    shipment_id: Optional[UUID] = None
    tracking_number: Optional[str] = None
    lead_id: Optional[UUID] = None
    notification_id: Optional[UUID] = None
    created_at: Optional[datetime] = None


class PlatformAlertsResponse(BaseModel):
    unread_count: int
    alerts: list[PlatformAlertItem] = Field(default_factory=list)
    generated_at: datetime

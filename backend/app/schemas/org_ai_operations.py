from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from app.schemas.ai_command_center import (
    LogisticsMapResponse,
    ShipmentIntelligenceResponse,
    TopRiskShipmentItem,
)


class WarehouseIntelItem(BaseModel):
    warehouse_id: str
    name: str
    load_percent: float
    inbound_today: int
    outbound_today: int
    avg_processing_minutes: float
    queue_length: int
    ai_note: Optional[str] = None


class FleetIntelSummary(BaseModel):
    drivers_online: int
    drivers_total: int
    vehicles_active: int
    vehicles_idle: int
    vehicles_delayed: int
    avg_route_efficiency: float
    fuel_efficiency_score: float
    optimization_hint: str


class OrgAiOperationsOverview(BaseModel):
    active_shipments: int
    delivered_today: int
    delayed_shipments: int
    drivers_online: int
    warehouses_active: int
    notifications_today: int
    operations_health_score: float
    eta_accuracy_percent: float
    ai_prediction_accuracy_percent: float
    ai_analyses_today: int
    ai_cost_today_usd: float
    average_confidence: float
    top_priority_shipments: list[TopRiskShipmentItem]
    daily_briefing: str
    fleet: FleetIntelSummary
    warehouses: list[WarehouseIntelItem]
    generated_at: str


class NotificationStatusSummary(BaseModel):
    email_sent: bool = False
    sms_sent: bool = False
    whatsapp_sent: bool = False
    last_notification_at: Optional[str] = None


class OrgShipmentIntelligence(ShipmentIntelligenceResponse):
    driver_name: Optional[str] = None
    driver_id: Optional[str] = None
    customer_sla_at_risk: bool = False
    customer_satisfaction_score: float = 92.0
    notifications: NotificationStatusSummary = Field(default_factory=NotificationStatusSummary)
    warehouse_intel: Optional[WarehouseIntelItem] = None
    fleet_note: Optional[str] = None

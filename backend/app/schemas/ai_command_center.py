from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class TopRiskShipmentItem(BaseModel):
    shipment_id: str
    tracking_number: str
    tenant_id: str
    tenant_name: str
    status: str
    risk_score: float
    delay_probability: float
    confidence_score: float
    is_urgent: bool = False


class TenantAiComparisonItem(BaseModel):
    tenant_id: str
    tenant_name: str
    active_shipments: int
    analyses_count: int
    total_cost_usd: float
    avg_risk_score: float
    avg_delay_probability: float


class AiCommandCenterOverviewResponse(BaseModel):
    active_shipments: int
    ai_analyses_today: int
    ai_cost_today_usd: float
    ai_cost_month_usd: float
    average_confidence: float
    delay_prediction_accuracy: float
    top_risk_shipments: list[TopRiskShipmentItem]
    tenant_comparison: list[TenantAiComparisonItem]
    generated_at: str


class MapPointKind(str):
    SHIPMENT = "shipment"
    WAREHOUSE = "warehouse"
    ORIGIN = "origin"
    DESTINATION = "destination"


class LogisticsMapPoint(BaseModel):
    id: str
    kind: str
    label: str
    lat: float
    lng: float
    tenant_id: Optional[str] = None
    tenant_name: Optional[str] = None
    shipment_id: Optional[str] = None
    status: Optional[str] = None
    risk_score: float = 0.0
    delay_probability: float = 0.0
    is_urgent: bool = False


class LogisticsMapResponse(BaseModel):
    points: list[LogisticsMapPoint]
    routes: list[dict[str, Any]] = Field(default_factory=list)
    total_shipments: int
    generated_at: str


class DelayContributorItem(BaseModel):
    key: str
    label: str
    percent: float


class RiskRadarValues(BaseModel):
    operational: float = 0.0
    weather: float = 0.0
    traffic: float = 0.0
    security: float = 0.0
    border: float = 0.0
    driver: float = 0.0


class ShipmentIntelligenceResponse(BaseModel):
    shipment_id: str
    tracking_number: str
    tenant_id: str
    tenant_name: str
    status: str
    customer_name: Optional[str] = None
    origin: dict[str, Any]
    destination: dict[str, Any]
    current_location: Optional[dict[str, Any]] = None
    current_lat: Optional[float] = None
    current_lng: Optional[float] = None
    original_eta: Optional[str] = None
    current_eta: Optional[str] = None
    eta_delta_minutes: Optional[int] = None
    risk_score: float
    delay_probability: float
    confidence_score: float
    delay_contributors: list[DelayContributorItem]
    risk_radar: RiskRadarValues
    ai_narrative: str
    recommendations: list[str]
    recent_analyses: list[dict[str, Any]] = Field(default_factory=list)
    performance_30d: dict[str, float] = Field(default_factory=dict)

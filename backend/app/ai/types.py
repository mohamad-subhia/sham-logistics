"""Shared datatypes for AI shipment intelligence input/output."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class IntelligenceInput:
    """Normalized shipment features fed into scoring providers."""

    tenant_id: str
    shipment_id: str
    distance_km: float
    traffic_level: float
    weather_score: float
    warehouse_load: float
    border_congestion: float = 0.0
    geopolitical_risk: float = 0.0
    theft_risk: float = 0.0
    driver_risk: float = 0.0
    route_deviation: float = 0.0
    # Extra shipment/route context (origin, SLA flags, signal payloads).
    context: dict[str, Any] = field(default_factory=dict)


@dataclass
class IntelligenceResult:
    """Scored intelligence output persisted to AIAnalysis and returned to clients."""

    provider: str
    model: str
    risk_score: float
    delay_probability: float
    anomaly_score: float
    confidence_score: float
    explanation: str
    factors: list[dict[str, Any]]
    output_payload: dict[str, Any] = field(default_factory=dict)
    cost_usd: float = 0.0

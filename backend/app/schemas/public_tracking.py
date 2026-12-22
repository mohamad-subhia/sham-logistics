from pydantic import BaseModel, Field
from datetime import datetime
from typing import Any, Optional


class PublicDeliveryInsight(BaseModel):
    """Customer-safe AI delivery prediction (no provider, cost, or internal IDs)."""

    delay_probability: float = Field(ge=0, le=1, default=0.0)
    risk_level: str = Field(default="low", description="low | medium | high")
    summary: Optional[str] = None
    factors: list[dict[str, Any]] = Field(default_factory=list)


class PublicShipmentResponse(BaseModel):
    """Minimal shipment info for unauthenticated tracking pages (no internal UUIDs)."""

    tracking_number: str
    status: str
    estimated_delivery: datetime
    origin: Optional[dict[str, Any]] = None
    destination: Optional[dict[str, Any]] = None
    current_location: Optional[dict[str, Any]] = None
    delivery_insight: Optional[PublicDeliveryInsight] = None

    class Config:
        from_attributes = True


class PublicTrackingEventItem(BaseModel):
    """Single history row for public tracking (no internal IDs)."""

    sequence: int = Field(..., ge=1, description="1-based event order in this response")
    status: str
    created_at: str
    event_time: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location: Optional[dict[str, Any]] = None
    event_type: str = "location_update"
    source: str = "unknown"
    delivery_insight: Optional[PublicDeliveryInsight] = None


class PublicTrackingHistoryResponse(BaseModel):
    tracking_number: str
    current_status: str
    current_location: Optional[dict[str, Any]] = None
    current_delivery_insight: Optional[PublicDeliveryInsight] = None
    events: list[PublicTrackingEventItem]
    total_events: int = 0

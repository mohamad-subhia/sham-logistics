from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from app.models.shipment import ShipmentStatus


class LocationSchema(BaseModel):
    """Location schema."""
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lng: float = Field(..., ge=-180, le=180, description="Longitude")
    address: str = Field(..., min_length=1, max_length=500, description="Address string")
    city: Optional[str] = Field(None, max_length=100)
    country: Optional[str] = Field(None, max_length=100)


class TrackingEventCreate(BaseModel):
    """Tracking event creation schema."""
    shipment_id: UUID
    status: ShipmentStatus
    location: LocationSchema
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    speed: Optional[float] = Field(None, ge=0, le=400)  # km/h, max ~400 for aircraft
    heading: Optional[float] = Field(None, ge=0, le=360)  # degrees
    altitude: Optional[float] = Field(None, ge=-500, le=50000)  # meters
    notes: Optional[str] = Field(None, max_length=1000)
    event_type: str = Field(default="location_update", max_length=100)
    source: Optional[str] = Field(None, max_length=50)  # e.g., "gps", "barcode", "manual"

    @field_validator("latitude")
    @classmethod
    def latitude_consistency(cls, v: float, info) -> float:
        """Ensure latitude in location matches latitude field."""
        if "location" in info.data and abs(v - info.data["location"].lat) > 0.0001:
            raise ValueError("Latitude must match location.lat")
        return v

    @field_validator("longitude")
    @classmethod
    def longitude_consistency(cls, v: float, info) -> float:
        """Ensure longitude in location matches longitude field."""
        if "location" in info.data and abs(v - info.data["location"].lng) > 0.0001:
            raise ValueError("Longitude must match location.lng")
        return v


class TrackingEventResponse(BaseModel):
    """Tracking event response schema."""
    id: UUID
    shipment_id: UUID
    tenant_id: UUID
    status: ShipmentStatus
    location: LocationSchema
    latitude: float
    longitude: float
    speed: Optional[float] = None
    heading: Optional[float] = None
    altitude: Optional[float] = None
    notes: Optional[str] = None
    event_type: str
    event_time: Optional[datetime] = None
    source: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TrackingHistoryResponse(BaseModel):
    """Tracking history response."""
    shipment_id: UUID
    current_status: ShipmentStatus
    current_location: LocationSchema
    events: List[TrackingEventResponse]
    total_events: int


class LiveLocationUpdate(BaseModel):
    """Live location update via WebSocket."""
    shipment_id: UUID
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    status: ShipmentStatus
    speed: Optional[float] = Field(None, ge=0)
    heading: Optional[float] = Field(None, ge=0, le=360)
    timestamp: datetime


class LiveTrackingUpdate(BaseModel):
    """Live tracking update via WebSocket - alias for compatibility."""
    shipment_id: UUID
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    status: ShipmentStatus
    speed: Optional[float] = Field(None, ge=0)
    heading: Optional[float] = Field(None, ge=0, le=360)
    timestamp: datetime

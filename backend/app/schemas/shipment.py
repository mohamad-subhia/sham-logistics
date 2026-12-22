from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Union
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


class ShipmentBase(BaseModel):
    """Base shipment schema."""
    tracking_number: str = Field(..., min_length=1, max_length=50, description="Unique tracking number")
    origin: LocationSchema
    destination: LocationSchema
    estimated_delivery: datetime = Field(..., description="Expected delivery datetime")
    weight_kg: float = Field(..., gt=0, le=1000000, description="Weight in kilograms")
    package_type: str = Field(default="package", max_length=100)
    description: str = Field(..., min_length=1, max_length=500)
    base_price: float = Field(..., ge=0, description="Base price")
    total_price: float = Field(..., ge=0, description="Total price including fees")
    notes: Optional[str] = Field(None, max_length=1000)
    is_urgent: bool = Field(default=False)

    @field_validator("total_price")
    @classmethod
    def total_price_ge_base_price(cls, v: float, info) -> float:
        """Ensure total price is >= base price."""
        if "base_price" in info.data and v < info.data["base_price"]:
            raise ValueError("Total price must be >= base price")
        return v


class ShipmentCreate(ShipmentBase):
    """Shipment creation schema."""
    customer_id: UUID
    driver_id: Optional[UUID] = None
    warehouse_id: Optional[UUID] = None
    #: Override end-customer email for tracking emails (optional; defaults to customer user email)
    notification_email: Optional[str] = Field(None, max_length=255)
    notification_phone_e164: Optional[str] = Field(None, max_length=32)
    mobile_notify_preference: Optional[str] = Field(
        None, description="auto | whatsapp | sms"
    )
    notify_on_location_updates: bool = True


class ShipmentUpdate(BaseModel):
    """Shipment update schema."""
    status: Optional[ShipmentStatus] = None
    driver_id: Optional[UUID] = None
    warehouse_id: Optional[UUID] = None
    notes: Optional[str] = Field(None, max_length=1000)
    current_location: Optional[LocationSchema] = None
    notification_email: Optional[str] = Field(None, max_length=255)
    notification_phone_e164: Optional[str] = Field(None, max_length=32)
    mobile_notify_preference: Optional[str] = Field(None, max_length=20)
    notify_on_location_updates: Optional[bool] = None


class ShipmentStatusUpdate(BaseModel):
    """Shipment status update schema."""
    status: ShipmentStatus
    notes: Optional[str] = Field(None, max_length=1000)


class ShipmentResponse(ShipmentBase):
    """Shipment response schema."""
    id: UUID
    tenant_id: UUID
    status: ShipmentStatus
    customer_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    warehouse_id: Optional[UUID] = None
    warehouse_name: Optional[str] = None
    notification_email: Optional[str] = None
    notification_phone_e164: Optional[str] = None
    mobile_notify_preference: Optional[str] = None
    notify_on_location_updates: bool = True
    current_location: Optional[LocationSchema] = None
    actual_delivery: Optional[datetime] = None
    pickup_time: Optional[datetime] = None
    ai_risk_score: float = Field(ge=0, le=1)
    ai_delay_probability: float = Field(ge=0, le=1)
    ai_risk_factors: Optional[Union[List[Dict[str, Any]], Dict[str, Any]]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


def shipment_to_response(shipment) -> ShipmentResponse:
    """Build API response with joined warehouse name when loaded."""
    resp = ShipmentResponse.model_validate(shipment)
    wh = getattr(shipment, "warehouse", None)
    wh_name = getattr(wh, "name", None) if wh is not None else None
    if not isinstance(wh_name, str):
        wh_name = None
    return resp.model_copy(update={"warehouse_name": wh_name})


class ShipmentListResponse(BaseModel):
    """Shipment list response with pagination."""
    items: List[ShipmentResponse]
    total: int
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int

from pydantic import BaseModel, Field
from typing import List
from uuid import UUID
from datetime import datetime

from app.models.shipment import ShipmentStatus
from app.schemas.shipment import LocationSchema


class PortalShipmentItem(BaseModel):
    """One row in the recipient dashboard (shipments across tenants)."""

    id: UUID
    tenant_id: UUID
    tenant_name: str = Field(..., description="Logistics company serving this shipment")
    tracking_number: str
    status: ShipmentStatus
    origin: LocationSchema
    destination: LocationSchema
    estimated_delivery: datetime
    customer_id: UUID
    notification_email: str | None = None
    created_at: datetime

    class Config:
        from_attributes = False


class PortalShipmentListResponse(BaseModel):
    items: List[PortalShipmentItem]
    total: int


def portal_item_from(shipment, tenant_name: str) -> PortalShipmentItem:
    return PortalShipmentItem(
        id=shipment.id,
        tenant_id=shipment.tenant_id,
        tenant_name=tenant_name,
        tracking_number=shipment.tracking_number,
        status=shipment.status,
        origin=LocationSchema.model_validate(shipment.origin),
        destination=LocationSchema.model_validate(shipment.destination),
        estimated_delivery=shipment.estimated_delivery,
        customer_id=shipment.customer_id,
        notification_email=shipment.notification_email,
        created_at=shipment.created_at,
    )

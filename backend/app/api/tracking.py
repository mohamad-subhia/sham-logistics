from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
import logging

from app.core.database import get_db
from app.api.deps import get_current_user, get_tenant_id_from_user, require_role
from app.models.user import UserRole
from app.schemas.tracking import (
    TrackingEventCreate,
    TrackingEventResponse,
    TrackingHistoryResponse,
    LocationSchema,
)
from app.services.tracking_service import TrackingService
from app.services.shipment_service import ShipmentService
from app.services.customer_location_notify import try_notify_customer_location_update
from app.api.shipment_access import user_can_view_shipment

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/location", response_model=TrackingEventResponse, status_code=status.HTTP_201_CREATED)
async def receive_location_update(
    request: TrackingEventCreate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """
    Receive a GPS location update from a driver device.

    Only drivers and logistics managers can submit location updates.
    """
    service = ShipmentService(db)
    shipment = await service.get_shipment(request.shipment_id, tenant_id)

    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    if current_user.role == UserRole.DRIVER:
        if not shipment.driver_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Shipment has no assigned driver",
            )
        if shipment.driver_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot update location for another driver's shipment",
            )
    elif current_user.role not in [
        UserRole.LOGISTICS_MANAGER,
        UserRole.ADMIN,
        UserRole.SUPER_ADMIN,
        UserRole.ORG_ADMIN,
        UserRole.WAREHOUSE_STAFF,
        UserRole.MANUFACTURER,
    ]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to record GPS for this shipment",
        )

    driver_for_event = (
        current_user.id if current_user.role == UserRole.DRIVER else shipment.driver_id
    )

    tracking_service = TrackingService(db)
    event = await tracking_service.process_location_update(
        shipment_id=request.shipment_id,
        tenant_id=tenant_id,
        latitude=request.latitude,
        longitude=request.longitude,
        status=request.status,
        speed=request.speed,
        heading=request.heading,
        altitude=request.altitude,
        source=request.source or "GPS",
        driver_id=driver_for_event,
    )

    if not event:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process location update",
        )

    # Best-effort customer alert; GPS persistence already committed in TrackingService.
    try:
        await try_notify_customer_location_update(db, request.shipment_id, tenant_id)
    except Exception:
        logger.exception(
            "Customer location notification failed after GPS update (non-fatal)"
        )

    return TrackingEventResponse.model_validate(event)


@router.get("/shipment/{shipment_id}", response_model=TrackingHistoryResponse)
async def get_tracking_history(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    limit: int = Query(100, ge=1, le=500),
):
    """
    Get complete tracking history for a shipment.

    Returns all location updates and status changes in chronological order.
    """
    service = ShipmentService(db)
    shipment = await service.get_shipment(shipment_id, tenant_id)

    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )
    if not user_can_view_shipment(current_user, shipment):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    tracking_service = TrackingService(db)
    events = await tracking_service.get_tracking_history(
        shipment_id, tenant_id, limit=limit
    )

    current_location = LocationSchema(
        lat=0,
        lng=0,
        address="Unknown",
    )
    if shipment.current_location:
        current_location = LocationSchema(**shipment.current_location)

    return TrackingHistoryResponse(
        shipment_id=shipment_id,
        current_status=shipment.status,
        current_location=current_location,
        events=[TrackingEventResponse.model_validate(e) for e in events],
        total_events=len(events),
    )


@router.get("/shipment/{shipment_id}/current", response_model=LocationSchema)
async def get_current_location(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Get current location of a shipment."""
    service = ShipmentService(db)
    shipment = await service.get_shipment(shipment_id, tenant_id)

    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )
    if not user_can_view_shipment(current_user, shipment):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    if not shipment.current_location:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No location data available yet",
        )

    return LocationSchema(**shipment.current_location)


@router.post("/simulate/{shipment_id}", status_code=status.HTTP_202_ACCEPTED)
async def start_simulation(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(
        require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.LOGISTICS_MANAGER)
    ),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    origin_lat: float = Query(...),
    origin_lng: float = Query(...),
    dest_lat: float = Query(...),
    dest_lng: float = Query(...),
    interval: float = Query(3.0, ge=1.0, le=60.0),
    num_points: int = Query(20, ge=5, le=100),
):
    """
    Start a driver movement simulation for testing/demo purposes.

    Only admin users can start simulations.
    """
    service = ShipmentService(db)
    shipment = await service.get_shipment(shipment_id, tenant_id)

    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    tracking_service = TrackingService(db)
    success = await tracking_service.simulate_driver_movement(
        shipment_id=shipment_id,
        tenant_id=tenant_id,
        origin=(origin_lat, origin_lng),
        destination=(dest_lat, dest_lng),
        update_interval_seconds=interval,
        num_points=num_points,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to start simulation (may already be running)",
        )

    return {"status": "simulation_started", "shipment_id": str(shipment_id)}


@router.delete("/simulate/{shipment_id}", status_code=status.HTTP_200_OK)
async def stop_simulation(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(
        require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN, UserRole.LOGISTICS_MANAGER)
    ),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Stop an active driver simulation."""
    service = ShipmentService(db)
    shipment = await service.get_shipment(shipment_id, tenant_id)

    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    tracking_service = TrackingService(db)
    success = await tracking_service.stop_simulation(shipment_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active simulation found",
        )

    return {"status": "simulation_stopped", "shipment_id": str(shipment_id)}

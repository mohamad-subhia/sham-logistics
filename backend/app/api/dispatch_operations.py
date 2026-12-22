"""Dispatch operational workflows API (Phase 14)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_id_from_user, require_role
from app.api.dispatch_ops_role_sets import (
    DISPATCH_OPS_EXECUTE_ROLES,
    DISPATCH_OPS_MANAGE_ROLES,
    DISPATCH_OPS_VIEW_ROLES,
)
from app.core.database import get_db
from app.models.dispatch_operations import DispatchEscalationStatus
from app.models.user import User
from app.schemas.dispatch_operations import (
    ActiveDriversResponse,
    BulkAssignRequest,
    BulkAssignResponse,
    DispatchManagerDashboardResponse,
    DispatchActivityListResponse,
    DispatchActivityResponse,
    DispatchShipmentUpdate,
    DispatcherDashboardResponse,
    DispatchNoteCreate,
    DispatchNoteListResponse,
    DispatchNoteResponse,
    EscalationCreate,
    EscalationListResponse,
    EscalationResponse,
    EscalationUpdate,
    HandleDelayRequest,
    OverrideAssignmentRequest,
    QueueResponse,
    ReassignRequest,
    RouteConflictsResponse,
)
from app.services.audit_service import audit_context_from_request
from app.services.dispatch_operations_service import DispatchOperationsService
from app.services.shipment_service import ShipmentService
from app.services.warehouse_service import WarehouseService
from app.models.user import UserRole
from app.models.shipment import ShipmentStatus
from app.schemas.shipment import ShipmentCreate, ShipmentResponse, shipment_to_response
from app.core.cache_invalidation import (
    invalidate_shipment_cache,
    invalidate_tenant_analytics_cache,
    invalidate_tenant_dispatch_cache,
)

router = APIRouter()

require_dispatch_view = require_role(*DISPATCH_OPS_VIEW_ROLES)
require_dispatch_execute = require_role(*DISPATCH_OPS_EXECUTE_ROLES)
require_dispatch_manage = require_role(*DISPATCH_OPS_MANAGE_ROLES)


@router.post("/shipments", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED)
async def create_dispatch_shipment(
    request: ShipmentCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    customer = await db.get(User, request.customer_id)
    if (
        customer is None
        or customer.tenant_id != tenant_id
        or customer.role != UserRole.CUSTOMER
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="customer_id must reference a CUSTOMER profile in your organization.",
        )

    if request.driver_id is not None:
        driver = await db.get(User, request.driver_id)
        if (
            driver is None
            or driver.tenant_id != tenant_id
            or driver.role != UserRole.DRIVER
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="driver_id must reference a DRIVER in your organization.",
            )

    if request.warehouse_id is not None:
        wh_svc = WarehouseService(db)
        wh = await wh_svc.get_active_warehouse(tenant_id, request.warehouse_id)
        if not wh:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="warehouse_id must reference an active warehouse in your organization.",
            )

    audit_ctx = audit_context_from_request(current_user, http_request)
    shipment_svc = ShipmentService(db)
    shipment = await shipment_svc.create_shipment(
        tenant_id=tenant_id,
        customer_id=request.customer_id,
        origin=request.origin.model_dump(),
        destination=request.destination.model_dump(),
        estimated_delivery=request.estimated_delivery,
        weight_kg=request.weight_kg,
        package_type=request.package_type,
        description=request.description,
        base_price=request.base_price,
        total_price=request.total_price,
        notes=request.notes,
        is_urgent=request.is_urgent,
        driver_id=request.driver_id,
        warehouse_id=request.warehouse_id,
        created_by=current_user.id,
        notification_email=request.notification_email,
        notification_phone_e164=request.notification_phone_e164,
        mobile_notify_preference=request.mobile_notify_preference,
        notify_on_location_updates=request.notify_on_location_updates,
        audit_ctx=audit_ctx,
        actor_role=current_user.role.value,
    )
    if not shipment:
        raise HTTPException(status_code=400, detail="Failed to create shipment")

    dispatch_svc = DispatchOperationsService(db)
    await dispatch_svc.record_manager_shipment_change(
        tenant_id=tenant_id,
        shipment_id=shipment.id,
        actor=current_user,
        audit_ctx=audit_ctx,
        action="shipment_created",
        details={"tracking_number": shipment.tracking_number},
    )
    await invalidate_tenant_analytics_cache(tenant_id)
    await invalidate_tenant_dispatch_cache(tenant_id)
    await invalidate_shipment_cache(tenant_id, shipment.id)
    refreshed = await shipment_svc.get_shipment(shipment.id, tenant_id)
    return shipment_to_response(refreshed)


@router.patch("/shipments/{shipment_id}", response_model=ShipmentResponse)
async def update_dispatch_shipment(
    shipment_id: UUID,
    request: DispatchShipmentUpdate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    shipment_svc = ShipmentService(db)
    shipment = await shipment_svc.get_shipment(shipment_id, tenant_id)
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    update_data = request.model_dump(exclude_unset=True)
    allowed = {
        "description",
        "package_type",
        "weight_kg",
        "base_price",
        "total_price",
        "notes",
        "is_urgent",
        "estimated_delivery",
        "driver_id",
        "warehouse_id",
        "notification_email",
        "notification_phone_e164",
        "mobile_notify_preference",
        "notify_on_location_updates",
    }
    update_data = {k: v for k, v in update_data.items() if k in allowed}
    if not update_data:
        return shipment_to_response(shipment)

    if "driver_id" in update_data and update_data["driver_id"] is not None:
        driver = await db.get(User, update_data["driver_id"])
        if driver is None or driver.tenant_id != tenant_id or driver.role != UserRole.DRIVER:
            raise HTTPException(status_code=400, detail="Invalid driver_id")
    if "warehouse_id" in update_data and update_data["warehouse_id"] is not None:
        wh_svc = WarehouseService(db)
        wh = await wh_svc.get_active_warehouse(tenant_id, update_data["warehouse_id"])
        if not wh:
            raise HTTPException(status_code=400, detail="Invalid warehouse_id")

    for key, value in update_data.items():
        setattr(shipment, key, value)
    shipment.updated_by = current_user.id

    audit_ctx = audit_context_from_request(current_user, http_request)
    dispatch_svc = DispatchOperationsService(db)
    await dispatch_svc.record_manager_shipment_change(
        tenant_id=tenant_id,
        shipment_id=shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        action="shipment_updated",
        details={"fields": sorted(update_data.keys())},
    )
    await invalidate_tenant_analytics_cache(tenant_id)
    await invalidate_tenant_dispatch_cache(tenant_id)
    await invalidate_shipment_cache(tenant_id, shipment_id)
    await db.refresh(shipment)
    return shipment_to_response(shipment)


@router.delete("/shipments/{shipment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dispatch_shipment(
    shipment_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    shipment_svc = ShipmentService(db)
    shipment = await shipment_svc.get_shipment(shipment_id, tenant_id)
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    shipment.status = ShipmentStatus.CANCELLED
    shipment.deleted_at = datetime.now(timezone.utc)
    shipment.updated_by = current_user.id
    audit_ctx = audit_context_from_request(current_user, http_request)
    dispatch_svc = DispatchOperationsService(db)
    await dispatch_svc.record_manager_shipment_change(
        tenant_id=tenant_id,
        shipment_id=shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        action="shipment_deleted",
        details={"status": ShipmentStatus.CANCELLED.value},
    )
    await invalidate_tenant_analytics_cache(tenant_id)
    await invalidate_tenant_dispatch_cache(tenant_id)
    await invalidate_shipment_cache(tenant_id, shipment_id)


@router.get("/activity", response_model=DispatchActivityListResponse)
async def list_dispatch_activity(
    shipment_id: Optional[UUID] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    items = await svc.list_activity(tenant_id, shipment_id=shipment_id, limit=limit)
    return DispatchActivityListResponse(
        items=[DispatchActivityResponse(**item) for item in items],
        total=len(items),
    )


@router.get("/dashboard/dispatcher", response_model=DispatcherDashboardResponse)
async def dispatcher_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    data = await svc.dispatcher_dashboard(tenant_id)
    return DispatcherDashboardResponse(**data)


@router.get("/dashboard/manager", response_model=DispatchManagerDashboardResponse)
async def manager_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    data = await svc.manager_dashboard(tenant_id)
    return DispatchManagerDashboardResponse(**data)


@router.get("/queue", response_model=QueueResponse)
async def assignment_queue(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    data = await svc.assignment_queue(tenant_id)
    return QueueResponse(items=data["items"], total=data["total"])


@router.get("/drivers/active", response_model=ActiveDriversResponse)
async def active_drivers(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    data = await svc.active_drivers(tenant_id)
    return ActiveDriversResponse(drivers=data["drivers"], total=data["total"])


@router.get("/conflicts/route", response_model=RouteConflictsResponse)
async def route_conflicts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    data = await svc.route_conflicts(tenant_id)
    return RouteConflictsResponse(conflicts=data["conflicts"], total=data["total"])


@router.post("/assign/bulk", response_model=BulkAssignResponse)
async def bulk_assign(
    body: BulkAssignRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    assignments = [
        {"shipment_id": item.shipment_id, "driver_id": item.driver_id}
        for item in body.assignments
    ]
    data = await svc.bulk_assign(
        tenant_id=tenant_id,
        actor=current_user,
        assignments=assignments,
        audit_ctx=audit_ctx,
    )
    return BulkAssignResponse(**data)


@router.post("/shipments/{shipment_id}/reassign")
async def reassign_shipment(
    shipment_id: UUID,
    body: ReassignRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    shipment = await svc.reassign_driver(
        tenant_id=tenant_id,
        shipment_id=shipment_id,
        driver_id=body.driver_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        note=body.note,
    )
    return {
        "id": str(shipment.id),
        "driver_id": str(shipment.driver_id),
        "status": shipment.status.value,
    }


@router.post("/override-assignment")
async def override_assignment(
    body: OverrideAssignmentRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    shipment = await svc.override_assignment(
        tenant_id=tenant_id,
        shipment_id=body.shipment_id,
        driver_id=body.driver_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        reason=body.reason,
    )
    return {
        "id": str(shipment.id),
        "driver_id": str(shipment.driver_id),
        "status": shipment.status.value,
    }


@router.post(
    "/shipments/{shipment_id}/notes",
    response_model=DispatchNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_dispatch_note(
    shipment_id: UUID,
    body: DispatchNoteCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    row = await svc.add_note(
        tenant_id=tenant_id,
        shipment_id=shipment_id,
        actor=current_user,
        body=body.body,
        audit_ctx=audit_ctx,
        is_internal=body.is_internal,
    )
    return DispatchNoteResponse(
        id=str(row.id),
        shipment_id=str(row.shipment_id),
        author_user_id=str(row.author_user_id) if row.author_user_id else None,
        body=row.body,
        is_internal=row.is_internal,
        created_at=row.created_at.isoformat(),
    )


@router.get("/shipments/{shipment_id}/notes", response_model=DispatchNoteListResponse)
async def list_dispatch_notes(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    items = await svc.list_notes(tenant_id, shipment_id)
    return DispatchNoteListResponse(
        items=[DispatchNoteResponse(**i) for i in items],
        total=len(items),
    )


@router.post("/escalations", response_model=EscalationResponse, status_code=status.HTTP_201_CREATED)
async def create_escalation(
    body: EscalationCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    row = await svc.create_escalation(
        tenant_id=tenant_id,
        actor=current_user,
        shipment_id=body.shipment_id,
        reason=body.reason,
        priority=body.priority,
        assigned_to_user_id=body.assigned_to_user_id,
        audit_ctx=audit_ctx,
    )
    shipment = await svc._get_shipment(tenant_id, row.shipment_id)
    return EscalationResponse(
        id=str(row.id),
        shipment_id=str(row.shipment_id),
        tracking_number=shipment.tracking_number,
        status=row.status.value,
        priority=row.priority.value,
        reason=row.reason,
        resolution_notes=row.resolution_notes,
        created_by_user_id=str(row.created_by_user_id) if row.created_by_user_id else None,
        assigned_to_user_id=str(row.assigned_to_user_id) if row.assigned_to_user_id else None,
        resolved_at=None,
        created_at=row.created_at.isoformat(),
    )


@router.patch("/escalations/{escalation_id}", response_model=EscalationResponse)
async def update_escalation(
    escalation_id: UUID,
    body: EscalationUpdate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    row = await svc.update_escalation(
        tenant_id=tenant_id,
        escalation_id=escalation_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        status=body.status,
        priority=body.priority,
        assigned_to_user_id=body.assigned_to_user_id,
        resolution_notes=body.resolution_notes,
    )
    shipment = await svc._get_shipment(tenant_id, row.shipment_id)
    return EscalationResponse(
        id=str(row.id),
        shipment_id=str(row.shipment_id),
        tracking_number=shipment.tracking_number,
        status=row.status.value,
        priority=row.priority.value,
        reason=row.reason,
        resolution_notes=row.resolution_notes,
        created_by_user_id=str(row.created_by_user_id) if row.created_by_user_id else None,
        assigned_to_user_id=str(row.assigned_to_user_id) if row.assigned_to_user_id else None,
        resolved_at=row.resolved_at.isoformat() if row.resolved_at else None,
        created_at=row.created_at.isoformat(),
    )


@router.post("/escalations/{escalation_id}/resolve", response_model=EscalationResponse)
async def resolve_escalation(
    escalation_id: UUID,
    http_request: Request,
    resolution_notes: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    row = await svc.update_escalation(
        tenant_id=tenant_id,
        escalation_id=escalation_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        status=DispatchEscalationStatus.RESOLVED,
        resolution_notes=resolution_notes,
    )
    shipment = await svc._get_shipment(tenant_id, row.shipment_id)
    return EscalationResponse(
        id=str(row.id),
        shipment_id=str(row.shipment_id),
        tracking_number=shipment.tracking_number,
        status=row.status.value,
        priority=row.priority.value,
        reason=row.reason,
        resolution_notes=row.resolution_notes,
        created_by_user_id=str(row.created_by_user_id) if row.created_by_user_id else None,
        assigned_to_user_id=str(row.assigned_to_user_id) if row.assigned_to_user_id else None,
        resolved_at=row.resolved_at.isoformat() if row.resolved_at else None,
        created_at=row.created_at.isoformat(),
    )


@router.get("/escalations", response_model=EscalationListResponse)
async def list_escalations(
    status_filter: Optional[DispatchEscalationStatus] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    items = await svc.list_escalations(tenant_id, status_filter=status_filter)
    return EscalationListResponse(
        items=[EscalationResponse(**i) for i in items],
        total=len(items),
    )


@router.post("/shipments/{shipment_id}/handle-delay")
async def handle_delayed_shipment(
    shipment_id: UUID,
    body: HandleDelayRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_dispatch_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = DispatchOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.handle_delay(
        tenant_id=tenant_id,
        shipment_id=shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        action=body.action,
        note=body.note,
        driver_id=body.driver_id,
        escalation_reason=body.escalation_reason,
    )
    return result

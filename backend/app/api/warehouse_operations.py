"""Warehouse operational workflows API (Phase 13)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_id_from_user, require_role
from app.api.warehouse_ops_role_sets import (
    WAREHOUSE_OPS_EXECUTE_ROLES,
    WAREHOUSE_OPS_MANAGE_ROLES,
    WAREHOUSE_OPS_VIEW_ROLES,
)
from app.core.database import get_db
from app.models.user import User
from app.models.warehouse_operations import WarehouseTaskStatus, WarehouseTaskType
from app.schemas.warehouse_operations import (
    ManagerDashboardResponse,
    ScanLookupRequest,
    ScanVerifyRequest,
    ShipmentOperationRequest,
    StaffDashboardResponse,
    WarehouseAnalyticsResponse,
    WarehouseTaskCreate,
    WarehouseTaskListResponse,
    WarehouseTaskResponse,
    WarehouseTaskStatusUpdate,
    WarehouseTransferCreate,
)
from app.services.audit_service import audit_context_from_request
from app.services.warehouse_operations_service import WarehouseOperationsService

router = APIRouter()

require_ops_view = require_role(*WAREHOUSE_OPS_VIEW_ROLES)
require_ops_execute = require_role(*WAREHOUSE_OPS_EXECUTE_ROLES)
require_ops_manage = require_role(*WAREHOUSE_OPS_MANAGE_ROLES)


@router.get("/dashboard/manager", response_model=ManagerDashboardResponse)
async def manager_dashboard(
    warehouse_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    data = await svc.manager_dashboard(tenant_id, warehouse_id)
    return ManagerDashboardResponse(**data)


@router.get("/dashboard/staff", response_model=StaffDashboardResponse)
async def staff_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    data = await svc.staff_dashboard(tenant_id, current_user)
    return StaffDashboardResponse(**data)


@router.get("/tasks", response_model=WarehouseTaskListResponse)
async def list_tasks(
    warehouse_id: Optional[UUID] = Query(None),
    assigned_to_me: bool = Query(False),
    status_filter: Optional[WarehouseTaskStatus] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    assigned = current_user.id if assigned_to_me else None
    items = await svc.list_tasks(
        tenant_id,
        warehouse_id=warehouse_id,
        assigned_to=assigned,
        status_filter=status_filter,
    )
    return WarehouseTaskListResponse(
        items=[WarehouseTaskResponse(**i) for i in items],
        total=len(items),
    )


@router.post("/tasks", response_model=WarehouseTaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    body: WarehouseTaskCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    row = await svc.create_task(
        tenant_id=tenant_id,
        warehouse_id=body.warehouse_id,
        task_type=body.task_type,
        title=body.title,
        actor=current_user,
        audit_ctx=audit_ctx,
        shipment_id=body.shipment_id,
        assigned_to_user_id=body.assigned_to_user_id,
        notes=body.notes,
        priority=body.priority,
    )
    await db.commit()
    return WarehouseTaskResponse(**row)


@router.patch("/tasks/{task_id}", response_model=WarehouseTaskResponse)
async def update_task_status(
    task_id: UUID,
    body: WarehouseTaskStatusUpdate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    row = await svc.update_task_status(
        tenant_id=tenant_id,
        task_id=task_id,
        new_status=body.status,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return WarehouseTaskResponse(**row)


@router.post("/operations/receive")
async def receive_shipment(
    body: ShipmentOperationRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.receive_shipment(
        tenant_id=tenant_id,
        warehouse_id=body.warehouse_id,
        shipment_id=body.shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        notes=body.notes,
    )
    await db.commit()
    return result


@router.post("/operations/move-to-storage")
async def move_to_storage(
    body: ShipmentOperationRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.move_to_storage(
        tenant_id=tenant_id,
        warehouse_id=body.warehouse_id,
        shipment_id=body.shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        location_code=body.location_code,
    )
    await db.commit()
    return result


@router.post("/operations/prepare-dispatch")
async def prepare_dispatch(
    body: ShipmentOperationRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.prepare_dispatch(
        tenant_id=tenant_id,
        warehouse_id=body.warehouse_id,
        shipment_id=body.shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        notes=body.notes,
    )
    await db.commit()
    return result


@router.post("/operations/load-vehicle")
async def load_vehicle(
    body: ShipmentOperationRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.load_vehicle(
        tenant_id=tenant_id,
        warehouse_id=body.warehouse_id,
        shipment_id=body.shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        vehicle_id=body.vehicle_id,
    )
    await db.commit()
    return result


@router.post("/transfers")
async def create_transfer(
    body: WarehouseTransferCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.create_transfer(
        tenant_id=tenant_id,
        source_warehouse_id=body.source_warehouse_id,
        destination_warehouse_id=body.destination_warehouse_id,
        shipment_id=body.shipment_id,
        actor=current_user,
        audit_ctx=audit_ctx,
        notes=body.notes,
    )
    await db.commit()
    return result


@router.post("/transfers/{transfer_id}/complete")
async def complete_transfer(
    transfer_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.complete_transfer(
        tenant_id=tenant_id,
        transfer_id=transfer_id,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return result


@router.post("/scan/lookup")
async def scan_lookup(
    body: ScanLookupRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    return await svc.scan_lookup(
        tenant_id, body.tracking_number, warehouse_id=body.warehouse_id
    )


@router.post("/scan/verify")
async def scan_verify(
    body: ScanVerifyRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.scan_verify(
        tenant_id=tenant_id,
        warehouse_id=body.warehouse_id,
        tracking_number=body.tracking_number,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return result


@router.post("/scan/record")
async def scan_record(
    body: ScanVerifyRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_execute),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    result = await svc.scan_record(
        tenant_id=tenant_id,
        warehouse_id=body.warehouse_id,
        tracking_number=body.tracking_number,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return result


@router.get("/warehouses/{warehouse_id}/analytics", response_model=WarehouseAnalyticsResponse)
async def warehouse_analytics(
    warehouse_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    data = await svc.warehouse_analytics(tenant_id, warehouse_id)
    return WarehouseAnalyticsResponse(**data)


@router.get("/warehouses/{warehouse_id}/shipments")
async def warehouse_shipments(
    warehouse_id: UUID,
    direction: Optional[str] = Query(None, pattern="^(inbound|outbound|delayed)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_ops_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    svc = WarehouseOperationsService(db)
    return await svc.list_warehouse_shipments(
        tenant_id, warehouse_id, direction=direction
    )

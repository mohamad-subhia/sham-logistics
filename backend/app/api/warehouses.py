"""Tenant-scoped warehouse REST API."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_id_from_user, require_role
from app.api.warehouse_role_sets import WAREHOUSE_MANAGE_ROLES, WAREHOUSE_VIEW_ROLES
from app.core.database import get_db
from app.models.user import User
from app.schemas.warehouse import (
    WarehouseCreate,
    WarehouseListResponse,
    WarehouseMetricsResponse,
    WarehouseResponse,
    WarehouseUpdate,
)
from app.audit.events import AuditEvent
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import audit_context_from_request
from app.services.warehouse_service import (
    WarehouseHasActiveShipmentsError,
    WarehouseService,
)

router = APIRouter()

require_warehouse_view = require_role(*WAREHOUSE_VIEW_ROLES)
require_warehouse_manage = require_role(*WAREHOUSE_MANAGE_ROLES)


@router.get("/metrics", response_model=WarehouseMetricsResponse)
async def warehouse_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_warehouse_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Aggregate warehouse and assigned-shipment counts for the tenant."""
    service = WarehouseService(db)
    metrics = await service.warehouse_metrics(tenant_id)
    return WarehouseMetricsResponse(**metrics)


@router.get("", response_model=WarehouseListResponse)
async def list_warehouses(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_warehouse_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    active_only: bool = Query(False),
):
    """List warehouses for the current tenant."""
    service = WarehouseService(db)
    items, total = await service.list_warehouses(
        tenant_id, skip=skip, limit=limit, active_only=active_only
    )
    return WarehouseListResponse(
        items=[WarehouseResponse(**row) for row in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.post("", response_model=WarehouseResponse, status_code=status.HTTP_201_CREATED)
async def create_warehouse(
    request: WarehouseCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_warehouse_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Create a warehouse in the current tenant."""
    service = WarehouseService(db)
    row = await service.create_warehouse(tenant_id, request.model_dump())
    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_warehouse_event(
        AuditEvent.WAREHOUSE_CREATED,
        warehouse_id=row["id"],
        tenant_id=tenant_id,
        new_values={"name": row.get("name"), "code": row.get("code")},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return WarehouseResponse(**row)


@router.get("/{warehouse_id}", response_model=WarehouseResponse)
async def get_warehouse(
    warehouse_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_warehouse_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Return one warehouse when it belongs to the current tenant."""
    service = WarehouseService(db)
    row = await service.get_warehouse(tenant_id, warehouse_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Warehouse not found",
        )
    return WarehouseResponse(**row)


@router.patch("/{warehouse_id}", response_model=WarehouseResponse)
async def update_warehouse(
    warehouse_id: UUID,
    request: WarehouseUpdate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_warehouse_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Update warehouse fields (tenant-scoped)."""
    service = WarehouseService(db)
    payload = request.model_dump(exclude_unset=True)
    if not payload:
        row = await service.get_warehouse(tenant_id, warehouse_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Warehouse not found",
            )
        return WarehouseResponse(**row)
    before = await service.get_warehouse(tenant_id, warehouse_id)
    row = await service.update_warehouse(tenant_id, warehouse_id, payload)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Warehouse not found",
        )
    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_warehouse_event(
        AuditEvent.WAREHOUSE_UPDATED,
        warehouse_id=warehouse_id,
        tenant_id=tenant_id,
        old_values=before,
        new_values=payload,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return WarehouseResponse(**row)


@router.delete("/{warehouse_id}", response_model=WarehouseResponse)
async def deactivate_warehouse(
    warehouse_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_warehouse_manage),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Soft-deactivate a warehouse (sets is_active=false)."""
    service = WarehouseService(db)
    try:
        row = await service.deactivate_warehouse(tenant_id, warehouse_id)
    except WarehouseHasActiveShipmentsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot deactivate warehouse with active shipments",
        )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Warehouse not found",
        )
    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_warehouse_event(
        AuditEvent.WAREHOUSE_DEACTIVATED,
        warehouse_id=warehouse_id,
        tenant_id=tenant_id,
        new_values={"is_active": False},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return WarehouseResponse(**row)

"""Audit log query, shipment history timeline, and export endpoints."""

from __future__ import annotations

import logging
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.audit_role_sets import (
    AUDIT_EXPORT_ROLES,
    AUDIT_PLATFORM_WIDE_ROLES,
    AUDIT_VIEW_ROLES,
    SHIPMENT_HISTORY_EXPORT_ROLES,
    SHIPMENT_HISTORY_VIEW_ROLES,
)
from app.api.deps import get_current_user, get_tenant_id_from_user, require_role
from app.api.shipment_access import user_can_view_shipment
from app.core.database import get_db
from app.models.user import User, UserRole
from app.schemas.audit import (
    AuditLogEntry,
    AuditLogListResponse,
    EntityActivityEntry,
    EntityActivityListResponse,
    ShipmentTimelineEvent,
    ShipmentTimelineResponse,
)
from app.services.audit_query_service import AuditQueryService
from app.services.export_service import ExportFormat, export_rows
from app.services.shipment_history_service import ShipmentHistoryService
from app.services.shipment_service import ShipmentService

router = APIRouter()
logger = logging.getLogger(__name__)

require_audit_view = require_role(*AUDIT_VIEW_ROLES)
require_audit_export = require_role(*AUDIT_EXPORT_ROLES)
require_shipment_history_view = require_role(*SHIPMENT_HISTORY_VIEW_ROLES)
require_shipment_history_export = require_role(*SHIPMENT_HISTORY_EXPORT_ROLES)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid datetime: {value}",
        ) from exc


def _platform_wide(current_user: User) -> bool:
    return current_user.role in AUDIT_PLATFORM_WIDE_ROLES


@router.get("/logs", response_model=AuditLogListResponse)
async def list_audit_logs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_audit_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    actor_user_id: UUID | None = Query(None),
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    entity_id: UUID | None = Query(None),
    shipment_id: UUID | None = Query(None),
    warehouse_id: UUID | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    filter_tenant_id: UUID | None = Query(None, description="Super admin only"),
):
    """Query immutable audit logs (tenant-scoped; super admin may filter by tenant)."""
    platform = _platform_wide(current_user)
    if not platform and filter_tenant_id and filter_tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    if platform:
        effective_tenant = filter_tenant_id
        platform_wide = filter_tenant_id is None
    else:
        effective_tenant = tenant_id
        platform_wide = False

    entity_id_filter = entity_id or shipment_id
    if shipment_id and entity_type is None:
        entity_type = "shipment"

    service = AuditQueryService(db)
    items, total = await service.list_audit_logs(
        tenant_id=effective_tenant,
        platform_wide=platform_wide,
        skip=skip,
        limit=limit,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id_filter,
        date_from=_parse_datetime(date_from),
        date_to=_parse_datetime(date_to),
        warehouse_id=warehouse_id,
    )
    return AuditLogListResponse(
        items=[AuditLogEntry(**row) for row in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/activity", response_model=EntityActivityListResponse)
async def list_entity_activity(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_audit_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    actor_user_id: UUID | None = Query(None),
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    entity_id: UUID | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    filter_tenant_id: UUID | None = Query(None, description="Super admin only"),
):
    """Query entity activity logs."""
    platform = _platform_wide(current_user)
    if not platform and filter_tenant_id and filter_tenant_id != tenant_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    if platform:
        effective_tenant = filter_tenant_id
        platform_wide = filter_tenant_id is None
    else:
        effective_tenant = tenant_id
        platform_wide = False

    service = AuditQueryService(db)
    items, total = await service.list_entity_activity(
        tenant_id=effective_tenant,
        platform_wide=platform_wide,
        skip=skip,
        limit=limit,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        date_from=_parse_datetime(date_from),
        date_to=_parse_datetime(date_to),
    )
    return EntityActivityListResponse(
        items=[EntityActivityEntry(**row) for row in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/export")
async def export_audit_logs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_audit_export),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    fmt: ExportFormat = Query("csv", alias="format"),
    actor_user_id: UUID | None = Query(None),
    action: str | None = Query(None),
    entity_type: str | None = Query(None),
    entity_id: UUID | None = Query(None),
    shipment_id: UUID | None = Query(None),
    warehouse_id: UUID | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
):
    """Export audit activity as CSV, Excel, or PDF."""
    platform = _platform_wide(current_user)
    entity_id_filter = entity_id or shipment_id
    if shipment_id and entity_type is None:
        entity_type = "shipment"

    service = AuditQueryService(db)
    items, _ = await service.list_audit_logs(
        tenant_id=tenant_id,
        platform_wide=platform,
        skip=0,
        limit=5000,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id_filter,
        date_from=_parse_datetime(date_from),
        date_to=_parse_datetime(date_to),
        warehouse_id=warehouse_id,
    )
    try:
        content, media_type, ext = export_rows(items, fmt, title="Audit Activity")
    except ImportError as exc:
        logger.exception("Audit export dependency missing for format=%s", fmt)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"Export format '{fmt}' is unavailable on this server. "
                "Install openpyxl/reportlab and rebuild the backend image."
            ),
        ) from exc
    except Exception as exc:
        logger.exception("Audit export failed for format=%s", fmt)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Audit export failed",
        ) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="audit-export.{ext}"'},
    )


@router.get("/shipments/{shipment_id}/timeline", response_model=ShipmentTimelineResponse)
async def get_shipment_timeline(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_shipment_history_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Full modification history for one shipment."""
    shipment_svc = ShipmentService(db)
    shipment = await shipment_svc.get_shipment(shipment_id, tenant_id)
    if shipment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    if not user_can_view_shipment(current_user, shipment):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    history_svc = ShipmentHistoryService(db)
    events = await history_svc.get_shipment_timeline(shipment_id, tenant_id)
    return ShipmentTimelineResponse(
        shipment_id=str(shipment_id),
        events=[ShipmentTimelineEvent(**e) for e in events],
        total=len(events),
    )


@router.get("/shipments/{shipment_id}/timeline/export")
async def export_shipment_timeline(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_shipment_history_export),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    fmt: ExportFormat = Query("csv", alias="format"),
):
    """Export shipment timeline as CSV, Excel, or PDF."""
    shipment_svc = ShipmentService(db)
    shipment = await shipment_svc.get_shipment(shipment_id, tenant_id)
    if shipment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    if not user_can_view_shipment(current_user, shipment):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    history_svc = ShipmentHistoryService(db)
    events = await history_svc.get_shipment_timeline(shipment_id, tenant_id)
    try:
        content, media_type, ext = export_rows(events, fmt, title="Shipment Timeline")
    except ImportError as exc:
        logger.exception("Timeline export dependency missing for format=%s", fmt)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"Export format '{fmt}' is unavailable on this server. "
                "Install openpyxl/reportlab and rebuild the backend image."
            ),
        ) from exc
    except Exception as exc:
        logger.exception("Timeline export failed for format=%s", fmt)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Timeline export failed",
        ) from exc
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="shipment-{shipment_id}-timeline.{ext}"'
        },
    )

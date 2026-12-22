"""Tenant-scoped notification delivery history."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_tenant_id_from_user, require_role
from app.api.notification_role_sets import (
    NOTIFICATION_RETRY_ROLES,
    NOTIFICATION_VIEW_ROLES,
)
from app.core.database import get_db
from app.models.notification import Notification
from app.models.user import User
from app.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
    NotificationRetryResponse,
    NotificationStatsResponse,
    body_preview,
    sanitize_notification_error,
)
from app.services.notification_service import NotificationRetryError, NotificationService
from app.audit.events import AuditEvent
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import audit_context_from_request

router = APIRouter()

require_notification_view = require_role(*NOTIFICATION_VIEW_ROLES)
require_notification_retry = require_role(*NOTIFICATION_RETRY_ROLES)


def _to_response(
    notification: Notification,
    tracking_number: str | None,
    *,
    include_body: bool = False,
) -> NotificationResponse:
    preview = body_preview(notification.body)
    detail_body = None
    if include_body and notification.body:
        detail_body = body_preview(notification.body, max_len=4000)
    return NotificationResponse(
        id=notification.id,
        channel=notification.channel,
        recipient=notification.recipient,
        subject=notification.subject,
        body_preview=preview,
        body=detail_body,
        status=notification.status,
        error_message=sanitize_notification_error(notification.error_message),
        sent_at=notification.sent_at,
        created_at=notification.created_at,
        shipment_id=notification.shipment_id,
        tracking_number=tracking_number,
    )


@router.get("/stats", response_model=NotificationStatsResponse)
async def notification_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_notification_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Aggregate delivery counts for the current tenant."""
    service = NotificationService(db)
    stats = await service.notification_stats(tenant_id)
    return NotificationStatsResponse(**stats)


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_notification_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: str | None = Query(None, description="Filter by status (SENT, FAILED, MOCK_SENT, …)"),
    channel: str | None = Query(None, description="Filter by channel (email, whatsapp, sms, …)"),
    shipment_id: UUID | None = Query(None),
    tracking_number: str | None = Query(None),
):
    """List notification delivery history for the current tenant."""
    service = NotificationService(db)
    rows, total = await service.list_notifications(
        tenant_id,
        skip=skip,
        limit=limit,
        status=status,
        channel=channel,
        shipment_id=shipment_id,
        tracking_number=tracking_number,
    )
    return NotificationListResponse(
        items=[_to_response(n, tn) for n, tn in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_notification_view),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Return a single notification when it belongs to the current tenant."""
    service = NotificationService(db)
    row = await service.get_notification(tenant_id, notification_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    notification, tracking_number = row
    return _to_response(notification, tracking_number, include_body=True)


@router.post("/{notification_id}/retry", response_model=NotificationRetryResponse)
async def retry_notification(
    notification_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_notification_retry),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Resend a failed notification; creates a new delivery history row."""
    service = NotificationService(db)
    try:
        notification, tracking_number = await service.retry_failed_notification(
            tenant_id, notification_id
        )
    except NotificationRetryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_notification_event(
        AuditEvent.NOTIFICATION_RETRY,
        notification_id=notification.id,
        tenant_id=tenant_id,
        new_values={
            "channel": notification.channel,
            "shipment_id": str(notification.shipment_id) if notification.shipment_id else None,
        },
        audit_ctx=audit_ctx,
    )
    await db.commit()

    return NotificationRetryResponse(
        ok=True,
        notification=_to_response(notification, tracking_number),
    )

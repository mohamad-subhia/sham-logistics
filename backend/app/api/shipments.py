from fastapi import APIRouter, Depends, HTTPException, status, Query, Response, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from app.core.config import settings
from app.core.database import get_db
from app.api.deps import (
    get_current_user,
    get_tenant_id_from_user,
    require_role,
)
from app.models.user import User, UserRole
from app.models.tenant import Tenant
from app.models.shipment import ShipmentStatus
from app.schemas.shipment import (
    ShipmentCreate,
    ShipmentUpdate,
    ShipmentStatusUpdate,
    ShipmentResponse,
    ShipmentListResponse,
    LocationSchema,
    shipment_to_response,
)
from app.schemas.notifications import SendTrackingUpdateBody
from app.services.shipment_service import (
    ShipmentService,
    DRIVER_STATUS_TRANSITIONS,
)
from app.services.tracking_service import TrackingService
from app.services.shipment_created_notify import notify_shipment_created_contacts
from app.services.shipment_status_notify import (
    notify_driver_assigned,
    notify_shipment_status_changed,
    notify_shipment_updated,
)
from app.services.email_dispatch import send_email
from app.services.mobile_dispatch import send_mobile_by_preference
from app.services.qr_gen import tracking_url_to_png, try_tracking_qr_png
from app.api.shipment_access import user_can_view_shipment
from app.api.shipment_role_sets import (
    SHIPMENT_ASSIGN_DRIVER_ROLES,
    SHIPMENT_CREATE_ROLES,
    SHIPMENT_NOTIFY_ROLES,
    SHIPMENT_UPDATE_STATUS_ROLES,
)
from app.services.tracking_notify import (
    public_tracking_url,
    build_tracking_email,
    build_whatsapp_message,
    normalize_customer_language,
    tenant_branding,
)
from app.services.warehouse_service import WarehouseService
from app.audit.events import AuditEvent, ShipmentAuditEvent
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import audit_context_from_request
from app.core.cache_invalidation import (
    invalidate_shipment_cache,
    invalidate_tenant_analytics_cache,
    invalidate_tenant_dispatch_cache,
)

router = APIRouter()


@router.get("", response_model=ShipmentListResponse)
async def list_shipments(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    status_filter: str = Query(None),
    is_urgent: bool = Query(None),
    driver_id: UUID = Query(None),
):
    """
    List shipments for the current tenant with filtering and pagination.

    Query parameters:
    - status_filter: Filter by status (created, picked_up, in_transit, delivered, delayed, cancelled)
    - is_urgent: Filter by urgency (true/false)
    - driver_id: Filter by assigned driver
    """
    service = ShipmentService(db)

    status_enum = None
    if status_filter:
        try:
            status_enum = ShipmentStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )

    shipments, total = await service.list_shipments(
        tenant_id=tenant_id,
        skip=skip,
        limit=limit,
        status_filter=status_enum,
        is_urgent_filter=is_urgent,
        driver_id_filter=driver_id,
        actor_role=current_user.role,
        actor_user_id=current_user.id,
    )

    return ShipmentListResponse(
        items=[shipment_to_response(s) for s in shipments],
        total=total,
        page=skip // limit + 1 if limit > 0 else 1,
        page_size=limit,
        total_pages=(total + limit - 1) // limit if limit > 0 else 1,
    )


@router.post("", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED)
async def create_shipment(
    request: ShipmentCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """
    Create a new shipment with automatic AI risk assessment.

    Only tenant staff with logistics/org privileges may create shipments.

    After a successful create, **automatic outbound notifications** are attempted for
    ``notification_email`` / ``notification_phone_e164`` on the shipment; each attempt
    inserts a row in ``notifications`` (SENT, FAILED, or MOCK_SENT for dev mobile mock).
    Shipment creation is **not** rolled back if notification dispatch fails.

    Manual reminder sends (same templates / transport) are available via
    ``POST /shipments/{shipment_id}/notify``; that endpoint **does not** write to
    ``notifications`` (fire-and-forget JSON response only).
    """
    if current_user.role not in SHIPMENT_CREATE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only logistics managers can create shipments",
        )

    cust = await db.get(User, request.customer_id)
    if (
        cust is None
        or cust.tenant_id != tenant_id
        or cust.role != UserRole.CUSTOMER
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="customer_id must reference a CUSTOMER profile in your organization.",
        )

    if request.driver_id is not None:
        drv = await db.get(User, request.driver_id)
        if (
            drv is None
            or drv.tenant_id != tenant_id
            or drv.role != UserRole.DRIVER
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
                detail=(
                    "warehouse_id must reference an active warehouse "
                    "in your organization."
                ),
            )

    service = ShipmentService(db)

    audit_ctx = audit_context_from_request(current_user, http_request)
    shipment = await service.create_shipment(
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
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create shipment. Check customer, driver, and warehouse IDs.",
        )

    await notify_shipment_created_contacts(db, shipment=shipment, customer=cust)
    await invalidate_tenant_analytics_cache(tenant_id)
    await invalidate_tenant_dispatch_cache(tenant_id)
    await invalidate_shipment_cache(tenant_id, shipment.id)

    shipment = await service.get_shipment(shipment.id, tenant_id)
    return shipment_to_response(shipment)


@router.get("/{shipment_id}", response_model=ShipmentResponse)
async def get_shipment(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Get a specific shipment with full details."""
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

    return shipment_to_response(shipment)


@router.put("/{shipment_id}", response_model=ShipmentResponse)
async def update_shipment(
    shipment_id: UUID,
    request: ShipmentUpdate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Update shipment details (non-status updates)."""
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
    if current_user.role == UserRole.DRIVER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Drivers cannot modify shipments through this endpoint",
        )

    _ALLOWED = frozenset(
        {
            "notes",
            "driver_id",
            "warehouse_id",
            "current_location",
            "notification_email",
            "notification_phone_e164",
            "mobile_notify_preference",
            "notify_on_location_updates",
        }
    )
    upd = request.model_dump(exclude_unset=True)
    old_snapshot = {
        k: getattr(shipment, k, None)
        for k in upd.keys()
        if k in _ALLOWED
    }
    for k in list(upd.keys()):
        if k not in _ALLOWED:
            del upd[k]
    if "warehouse_id" in upd and upd["warehouse_id"] is not None:
        wh_svc = WarehouseService(db)
        wh = await wh_svc.get_active_warehouse(tenant_id, upd["warehouse_id"])
        if not wh:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "warehouse_id must reference an active warehouse "
                    "in your organization."
                ),
            )
    if "current_location" in upd:
        loc = upd.pop("current_location")
        shipment.current_location = loc
    for key, value in upd.items():
        if key in ("notification_email", "notification_phone_e164") and value == "":
            value = None
        setattr(shipment, key, value)

    shipment.updated_by = current_user.id

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_shipment_event(
        AuditEvent.SHIPMENT_UPDATED,
        shipment_id=shipment_id,
        tenant_id=tenant_id,
        old_values={k: str(v) if v is not None else None for k, v in old_snapshot.items()},
        new_values={k: str(v) if v is not None else None for k, v in upd.items()},
        audit_ctx=audit_ctx,
        change_type=ShipmentAuditEvent.FIELD_UPDATE,
        field_name=",".join(upd.keys()) if upd else None,
    )

    await db.commit()
    await db.refresh(shipment, attribute_names=["warehouse"])

    changed = {
        k: upd[k]
        for k in upd
        if str(old_snapshot.get(k)) != str(upd.get(k))
    }
    if changed:
        try:
            await notify_shipment_updated(db, shipment=shipment, changed_fields=changed)
            if "driver_id" in changed and shipment.driver_id:
                driver = await db.get(User, shipment.driver_id)
                if driver:
                    await notify_driver_assigned(db, shipment=shipment, driver=driver)
        except Exception:
            pass
    await invalidate_tenant_analytics_cache(tenant_id)
    await invalidate_tenant_dispatch_cache(tenant_id)
    await invalidate_shipment_cache(tenant_id, shipment_id)

    return shipment_to_response(shipment)


@router.patch("/{shipment_id}/status", response_model=ShipmentResponse)
async def update_shipment_status(
    shipment_id: UUID,
    request: ShipmentStatusUpdate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """
    Update shipment status with state machine validation.

    Staff: see ShipmentService.VALID_STATUS_TRANSITIONS.

    Assigned driver (same tenant, shipment.driver_id == user): only
    DRIVER_STATUS_TRANSITIONS:
    - assigned -> picked_up
    - picked_up -> in_transit, delayed
    - in_transit -> delivered, delayed
    - delayed -> in_transit, delivered
    (delivered / cancelled are terminal for drivers.)
    """
    service = ShipmentService(db)
    shipment = await service.get_shipment(shipment_id, tenant_id)
    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    if not user_can_view_shipment(current_user, shipment):
        if current_user.role == UserRole.DRIVER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot update shipment status for this shipment",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    transition_allowlist = None

    if current_user.role == UserRole.DRIVER:
        allowed = DRIVER_STATUS_TRANSITIONS.get(shipment.status, [])
        if request.status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid status transition",
            )
        transition_allowlist = allowed
    elif current_user.role not in SHIPMENT_UPDATE_STATUS_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to change shipment status",
        )

    audit_ctx = audit_context_from_request(current_user, http_request)
    old_status = shipment.status
    shipment = await service.update_shipment_status(
        shipment_id=shipment_id,
        tenant_id=tenant_id,
        new_status=request.status,
        notes=request.notes,
        changed_by=current_user.id,
        transition_allowlist=transition_allowlist,
        audit_ctx=audit_ctx,
        actor_role=current_user.role.value,
    )

    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid status transition",
        )

    try:
        await notify_shipment_status_changed(
            db,
            shipment=shipment,
            old_status=old_status,
            new_status=shipment.status,
        )
    except Exception:
        pass
    await invalidate_tenant_analytics_cache(tenant_id)
    await invalidate_tenant_dispatch_cache(tenant_id)
    await invalidate_shipment_cache(tenant_id, shipment_id)

    return shipment_to_response(shipment)


@router.post("/{shipment_id}/assign-driver", response_model=ShipmentResponse)
async def assign_driver(
    shipment_id: UUID,
    http_request: Request,
    driver_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*SHIPMENT_ASSIGN_DRIVER_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Assign a driver to a shipment."""
    service = ShipmentService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    shipment = await service.assign_driver(
        shipment_id,
        tenant_id,
        driver_id,
        changed_by=current_user.id,
        audit_ctx=audit_ctx,
        actor_role=current_user.role.value,
    )

    if not shipment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to assign driver or shipment not found",
        )

    try:
        driver = await db.get(User, driver_id)
        if driver:
            await notify_driver_assigned(db, shipment=shipment, driver=driver)
    except Exception:
        pass
    await invalidate_tenant_dispatch_cache(tenant_id)
    await invalidate_shipment_cache(tenant_id, shipment_id)

    return shipment_to_response(shipment)


@router.get("/{shipment_id}/tracking", response_model=list)
async def get_tracking_history(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    limit: int = Query(100, ge=1, le=500),
):
    """Get complete tracking history for a shipment."""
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

    return [
        {
            "id": str(e.id),
            "status": e.status.value,
            "location": e.location,
            "latitude": e.latitude,
            "longitude": e.longitude,
            "speed": e.speed,
            "heading": e.heading,
            "event_type": e.event_type,
            "source": e.source,
            "created_at": e.created_at.isoformat(),
        }
        for e in events
    ]


@router.get("/{shipment_id}/tracking-qr.png")
async def shipment_tracking_qr_png(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """PNG QR code encoding the public tracking URL for this shipment."""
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
    url = public_tracking_url(shipment.tracking_number)
    png = tracking_url_to_png(url)
    return Response(
        content=png,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=300"},
    )


@router.post("/{shipment_id}/notify")
async def notify_customer_tracking(
    shipment_id: UUID,
    body: SendTrackingUpdateBody,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*SHIPMENT_NOTIFY_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """
    Email and/or mobile (WhatsApp or SMS) the customer a link to the public tracking page.

    Uses shipment.notification_email when set, else the customer user's email.
    Mobile uses shipment.notification_phone_e164, override body, or customer phone.

    This route **sends** via SMTP/Twilio when enabled; it does **not** insert rows into
    the ``notifications`` table. Persisted notification history is produced by the
    **shipment create** flow (``notify_shipment_created_contacts``).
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

    result = await db.execute(select(User).where(User.id == shipment.customer_id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer user not found for this shipment",
        )

    url = public_tracking_url(shipment.tracking_number)
    tenant_result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    branding = tenant_branding(tenant_result.scalar_one_or_none())
    language = normalize_customer_language(user=customer, shipment=shipment)
    qr_png = try_tracking_qr_png(url)
    subj, text, html = build_tracking_email(
        customer.full_name or "Customer",
        shipment.tracking_number,
        url,
        branding=branding,
        qr_available=qr_png is not None,
        language=language,
    )

    warnings: list[str] = []
    email_sent = False
    mobile_sent = False
    mobile_channel = "none"

    email_to = (
        (shipment.notification_email or "").strip() or (customer.email or "").strip()
    )

    if body.send_email:
        if not email_to:
            warnings.append("email_missing_set_notification_email_or_customer_email")
        elif not settings.EMAIL_ENABLED:
            warnings.append("email_disabled_set_EMAIL_ENABLED_true_and_SMTP")
        else:
            email_sent = await send_email(
                email_to,
                subj,
                text,
                html_body=html,
                inline_image=(qr_png, "tracking_qr") if qr_png else None,
            )
            if not email_sent:
                warnings.append("email_send_failed_check_smtp_logs")

    want_mobile = body.send_mobile or body.send_whatsapp
    wa_phone = (
        (body.whatsapp_phone_e164 or "").strip()
        or (shipment.notification_phone_e164 or "").strip()
        or (customer.phone_number or "").strip()
    )
    if want_mobile:
        if not wa_phone:
            warnings.append(
                "mobile_missing_phone_set_shipment_notification_phone_or_customer"
            )
        elif (
            not (
                settings.NOTIFICATION_MOBILE_DEV_MOCK
                and settings.ENVIRONMENT == "development"
            )
            and not settings.WHATSAPP_ENABLED
            and not settings.SMS_ENABLED
        ):
            warnings.append(
                "mobile_disabled_enable_WHATSAPP_or_SMS_and_configure_TWILIO"
            )
        else:
            msg = build_whatsapp_message(
                shipment.tracking_number, url, branding=branding, language=language
            )
            mobile_sent, mobile_channel = await send_mobile_by_preference(
                wa_phone, msg, shipment.mobile_notify_preference
            )
            if not mobile_sent:
                warnings.append("mobile_send_failed_check_twilio_logs")

    return {
        "tracking_url": url,
        "email_sent": email_sent,
        "whatsapp_sent": mobile_channel == "whatsapp",
        "sms_sent": mobile_channel == "sms",
        "mobile_sent": mobile_sent,
        "mobile_channel": mobile_channel,
        "warnings": warnings,
    }

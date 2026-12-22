"""Unauthenticated read-only tracking and sales contact endpoints (shared links / QR)."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.ai_analysis import AIAnalysis
from app.models.tenant import Tenant
from app.services.tenant_logo_service import logo_storage_path, resolve_logo_content_type
from app.schemas.public_tracking import (
    PublicDeliveryInsight,
    PublicShipmentResponse,
    PublicTrackingHistoryResponse,
    PublicTrackingEventItem,
)
from app.services.delivery_insight_service import (
    build_insight_from_analysis,
    build_insight_from_shipment,
    match_analysis_to_event_ms,
)
from app.services.shipment_service import ShipmentService
from app.services.tracking_service import TrackingService
from app.schemas.sales_crm import PublicContactRequest, PublicContactResponse
from app.services.sales_crm_service import SalesCrmService

router = APIRouter()


async def _tenant_ai_enabled(db: AsyncSession, tenant_id: UUID) -> bool:
    """Whether tenant has AI features enabled (gates public delivery insights)."""
    tenant = await db.get(Tenant, tenant_id)
    return bool(tenant and tenant.ai_enabled)


async def _load_shipment_analyses(
    db: AsyncSession, tenant_id: UUID, shipment_id: UUID, limit: int = 50
) -> list[AIAnalysis]:
    """Load recent AIAnalysis rows for matching insights to tracking events."""
    rows = (
        await db.execute(
            select(AIAnalysis)
            .where(
                AIAnalysis.tenant_id == tenant_id,
                AIAnalysis.shipment_id == shipment_id,
            )
            .order_by(AIAnalysis.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return list(rows)


@router.get("/tenant-logos/{tenant_id}")
async def public_tenant_logo(
    tenant_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Redirect to CDN logo URL (R2) or legacy on-disk file."""
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    if tenant.logo_url and tenant.logo_url.startswith("http"):
        from app.services.storage.file_storage_service import file_storage

        logo = tenant.logo_url.strip()
        if "/public/tenant-logos/" in logo:
            key = f"images/{tenant_id}/medium.webp"
            return RedirectResponse(
                file_storage.cdn_public_url(key), status_code=302
            )
        return RedirectResponse(logo, status_code=302)

    path = logo_storage_path(tenant_id)
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logo not found")

    return FileResponse(
        path,
        media_type=resolve_logo_content_type(path),
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/track/{tracking_number}", response_model=PublicShipmentResponse)
async def public_get_shipment(
    tracking_number: str,
    db: AsyncSession = Depends(get_db),
):
    """Current shipment status and optional AI delivery insight by tracking number."""
    svc = ShipmentService(db)
    s = await svc.get_shipment_by_tracking_number(tracking_number)
    if not s:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )

    delivery_insight: PublicDeliveryInsight | None = None
    if await _tenant_ai_enabled(db, s.tenant_id):
        delivery_insight = build_insight_from_shipment(s)
        if delivery_insight and not delivery_insight.summary:
            analyses = await _load_shipment_analyses(db, s.tenant_id, s.id, limit=1)
            if analyses:
                latest = build_insight_from_analysis(analyses[0])
                delivery_insight = PublicDeliveryInsight(
                    delay_probability=delivery_insight.delay_probability,
                    risk_level=delivery_insight.risk_level,
                    summary=latest.summary,
                    factors=delivery_insight.factors or latest.factors,
                )

    return PublicShipmentResponse(
        tracking_number=s.tracking_number,
        status=s.status.value,
        estimated_delivery=s.estimated_delivery,
        origin=s.origin,
        destination=s.destination,
        current_location=s.current_location,
        delivery_insight=delivery_insight,
    )


@router.get("/track/{tracking_number}/history", response_model=PublicTrackingHistoryResponse)
async def public_get_history(
    tracking_number: str,
    db: AsyncSession = Depends(get_db),
    limit: int = 100,
):
    """Chronological tracking events with per-event delivery insights when AI is enabled."""
    svc = ShipmentService(db)
    s = await svc.get_shipment_by_tracking_number(tracking_number)
    if not s:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )
    ts = TrackingService(db)
    events = await ts.get_tracking_history(s.id, s.tenant_id, limit=limit)

    current_delivery_insight: PublicDeliveryInsight | None = None
    analyses: list[AIAnalysis] = []
    if await _tenant_ai_enabled(db, s.tenant_id):
        current_delivery_insight = build_insight_from_shipment(s)
        analyses = await _load_shipment_analyses(db, s.tenant_id, s.id, limit=50)

    used_analysis_ids: set[UUID] = set()
    public_events: list[PublicTrackingEventItem] = []

    for idx, e in enumerate(events):
        event_insight: PublicDeliveryInsight | None = None
        if analyses:
            event_ms = None
            if e.event_time:
                event_ms = int(e.event_time.timestamp() * 1000)
            elif e.created_at:
                event_ms = int(e.created_at.timestamp() * 1000)
            if event_ms is not None:
                matched = match_analysis_to_event_ms(event_ms, analyses, used_analysis_ids)
                if matched:
                    used_analysis_ids.add(matched.id)
                    event_insight = build_insight_from_analysis(matched)

        public_events.append(
            PublicTrackingEventItem(
                sequence=idx + 1,
                status=e.status.value,
                created_at=e.created_at.isoformat(),
                event_time=e.event_time.isoformat() if e.event_time else None,
                latitude=e.latitude,
                longitude=e.longitude,
                location=e.location,
                event_type=e.event_type,
                source=e.source,
                delivery_insight=event_insight,
            )
        )

    return PublicTrackingHistoryResponse(
        tracking_number=s.tracking_number,
        current_status=s.status.value,
        current_location=s.current_location,
        current_delivery_insight=current_delivery_insight,
        events=public_events,
        total_events=len(events),
    )


@router.post("/sales/contact", response_model=PublicContactResponse, status_code=status.HTTP_201_CREATED)
async def public_contact_sales(
    body: PublicContactRequest,
    db: AsyncSession = Depends(get_db),
):
    """Submit a public sales/lead inquiry without authentication (marketing site form)."""
    svc = SalesCrmService(db)
    row = await svc.submit_public_inquiry(
        inquiry_type=body.inquiry_type,
        contact_name=body.contact_name,
        company_name=body.company_name,
        phone=body.phone,
        email=str(body.email),
        requested_plan=body.requested_plan,
        message=body.message,
    )
    return PublicContactResponse(
        id=str(row.id),
        inquiry_type=row.inquiry_type.value,
        status=row.status.value,
    )

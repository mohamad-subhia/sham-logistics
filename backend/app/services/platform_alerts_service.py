"""Aggregated platform alerts feed for super-admin."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.onboarding import ActivationStatus
from app.models.sales_crm import SalesLead, SalesLeadSource, SalesLeadStatus
from app.models.shipment import Shipment, ShipmentStatus
from app.models.tenant import Tenant
from app.schemas.platform_alerts import PlatformAlertItem, PlatformAlertsResponse
from app.services.ai_command_center_service import AiCommandCenterService

_TERMINAL = {ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED}


def _command_center_shipment_href(shipment_id: UUID | str) -> str:
    """Deep link into AI command center for one shipment."""
    return f"/admin/ai-command-center?shipment={shipment_id}"


def _lead_href(lead_id: UUID) -> str:
    """CRM lead detail path for admin review."""
    return f"/admin/crm/leads/{lead_id}"


class PlatformAlertsService:
    """Builds unified alert feed from AI risk, notifications, CRM, and fleet data."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_alerts(self, *, limit: int = 50) -> PlatformAlertsResponse:
        """Aggregate, rank, and cap alerts for the super-admin UI."""
        now = datetime.now(timezone.utc)
        since_24h = now - timedelta(hours=24)
        alerts: list[PlatformAlertItem] = []

        # High-risk shipments from AI command center overview.
        overview = await AiCommandCenterService(self.db).get_overview(None)
        for item in overview.top_risk_shipments[:12]:
            score = max(item.risk_score, item.delay_probability)
            severity = "danger" if score >= 0.7 else "warning"
            sid = UUID(str(item.shipment_id))
            alerts.append(
                PlatformAlertItem(
                    id=f"risk:{item.shipment_id}",
                    category="high_risk_shipment",
                    severity=severity,
                    action="open_shipment_intel",
                    title=item.tracking_number,
                    message=(
                        f"{item.tenant_name} — risk {(item.risk_score * 100):.0f}%, "
                        f"delay {(item.delay_probability * 100):.0f}%"
                    ),
                    href=_command_center_shipment_href(sid),
                    tenant_id=UUID(str(item.tenant_id)) if item.tenant_id else None,
                    tenant_name=item.tenant_name,
                    shipment_id=sid,
                    tracking_number=item.tracking_number,
                )
            )

        # Notification delivery failures in the last 24 hours.
        failed_rows = await self.db.execute(
            select(
                Notification.id,
                Notification.recipient,
                Notification.channel,
                Notification.created_at,
                Notification.shipment_id,
                Tenant.id,
                Tenant.name,
            )
            .join(Tenant, Tenant.id == Notification.tenant_id)
            .where(
                Notification.status == "FAILED",
                Notification.created_at >= since_24h,
            )
            .order_by(Notification.created_at.desc())
            .limit(10)
        )
        for row in failed_rows.all():
            nid, recipient, channel, created_at, shipment_id, tenant_id, tenant_name = row
            href = (
                _command_center_shipment_href(shipment_id)
                if shipment_id
                else "/admin/crm"
            )
            alerts.append(
                PlatformAlertItem(
                    id=f"notif:{nid}",
                    category="failed_notification",
                    severity="warning",
                    action="review_failed_delivery",
                    title=f"Failed {channel} delivery",
                    message=f"{tenant_name} → {recipient}",
                    href=href,
                    tenant_id=tenant_id,
                    tenant_name=tenant_name,
                    shipment_id=shipment_id,
                    notification_id=nid,
                    created_at=created_at,
                )
            )

        # New self-registration leads awaiting sales review.
        pending_leads = await self.db.execute(
            select(SalesLead)
            .where(
                SalesLead.lead_source == SalesLeadSource.REGISTRATION,
                SalesLead.status == SalesLeadStatus.NEW,
            )
            .order_by(SalesLead.created_at.desc())
            .limit(8)
        )
        for lead in pending_leads.scalars().all():
            alerts.append(
                PlatformAlertItem(
                    id=f"lead:{lead.id}",
                    category="registration_lead",
                    severity="info",
                    action="review_registration",
                    title=lead.company_name or lead.contact_name,
                    message=f"New registration — {lead.email}",
                    href=_lead_href(lead.id),
                    lead_id=lead.id,
                    created_at=lead.created_at,
                )
            )

        # Tenants pending platform admin activation approval.
        pending_activation = await self.db.execute(
            select(SalesLead)
            .where(SalesLead.activation_status == ActivationStatus.PENDING_ADMIN)
            .order_by(SalesLead.updated_at.desc())
            .limit(8)
        )
        for lead in pending_activation.scalars().all():
            alerts.append(
                PlatformAlertItem(
                    id=f"activation:{lead.id}",
                    category="tenant_activation",
                    severity="warning",
                    action="approve_tenant",
                    title=lead.company_name or lead.contact_name,
                    message=f"Awaiting platform approval — {lead.email}",
                    href=_lead_href(lead.id),
                    lead_id=lead.id,
                    created_at=lead.updated_at or lead.created_at,
                )
            )

        # Fleet-wide count of non-terminal urgent shipments.
        urgent_count = int(
            await self.db.scalar(
                select(func.count())
                .select_from(Shipment)
                .where(
                    Shipment.is_urgent.is_(True),
                    Shipment.status.notin_(list(_TERMINAL)),
                )
            )
            or 0
        )
        if urgent_count > 0:
            alerts.append(
                PlatformAlertItem(
                    id="urgent:active",
                    category="urgent_shipment",
                    severity="danger",
                    action="monitor_urgent_fleet",
                    title=f"{urgent_count} urgent active shipments",
                    message="Review high-priority shipments across all tenants",
                    href="/admin/ai-command-center",
                )
            )

        # Prioritize critical alerts, then newer items.
        severity_rank = {"danger": 0, "warning": 1, "info": 2}
        alerts.sort(
            key=lambda a: (
                severity_rank.get(a.severity, 9),
                -(a.created_at.timestamp() if a.created_at else 0),
            )
        )
        alerts = alerts[:limit]

        return PlatformAlertsResponse(
            unread_count=len(alerts),
            alerts=alerts,
            generated_at=now,
        )

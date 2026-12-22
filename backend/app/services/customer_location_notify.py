"""Email / mobile alerts when driver sends a location update (throttled)."""

import logging
from datetime import datetime, timezone, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.shipment import Shipment
from app.models.tenant import Tenant
from app.models.user import User
from app.services.email_dispatch import send_email
from app.services.mobile_dispatch import send_mobile_by_preference
from app.services.qr_gen import try_tracking_qr_png
from app.services.tracking_notify import (
    build_location_update_email,
    build_location_update_sms,
    normalize_customer_language,
    public_tracking_url,
    tenant_branding,
)

logger = logging.getLogger(__name__)


def _status_label(status) -> str:
    try:
        return status.value if hasattr(status, "value") else str(status)
    except Exception:
        return str(status)


async def try_notify_customer_location_update(
    db: AsyncSession,
    shipment_id: UUID,
    tenant_id: UUID,
) -> None:
    """
    Send throttled email/SMS to the end customer when GPS updates arrive.
    Uses shipment.notification_* first, then linked customer user.
    """
    try:
        result = await db.execute(
            select(Shipment).where(
                Shipment.id == shipment_id,
                Shipment.tenant_id == tenant_id,
            )
        )
        shipment = result.scalar_one_or_none()
        if not shipment or not shipment.notify_on_location_updates:
            return

        now = datetime.now(timezone.utc)
        interval = timedelta(
            minutes=max(1, settings.CUSTOMER_LOCATION_NOTIFY_INTERVAL_MINUTES)
        )
        if shipment.last_location_notified_at:
            if now - shipment.last_location_notified_at < interval:
                return

        if not shipment.current_location:
            return

        ures = await db.execute(select(User).where(User.id == shipment.customer_id))
        customer = ures.scalar_one_or_none()
        if not customer:
            return

        tenant_result = await db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        branding = tenant_branding(tenant_result.scalar_one_or_none())
        language = normalize_customer_language(user=customer, shipment=shipment)

        addr = (shipment.current_location or {}).get("address") or "—"
        url = public_tracking_url(shipment.tracking_number)
        st = _status_label(shipment.status)
        name = customer.full_name or "Customer"

        email_to = (shipment.notification_email or customer.email or "").strip()
        phone = (shipment.notification_phone_e164 or (customer.phone_number or "")).strip()

        sent_any = False

        if email_to and settings.EMAIL_ENABLED:
            qr_png = try_tracking_qr_png(url)
            subj, text, html = build_location_update_email(
                name,
                shipment.tracking_number,
                st,
                addr,
                url,
                branding=branding,
                qr_available=qr_png is not None,
                language=language,
            )
            if await send_email(
                email_to,
                subj,
                text,
                html_body=html,
                inline_image=(qr_png, "tracking_qr") if qr_png else None,
            ):
                sent_any = True

        if phone:
            body = build_location_update_sms(
                shipment.tracking_number,
                st,
                addr,
                url,
                branding=branding,
                language=language,
            )
            ok, _ch = await send_mobile_by_preference(
                phone, body, shipment.mobile_notify_preference
            )
            if ok:
                sent_any = True

        if sent_any:
            shipment.last_location_notified_at = now
            await db.commit()

    except Exception as e:
        logger.exception("customer location notify failed: %s", e)
        try:
            await db.rollback()
        except Exception:
            pass

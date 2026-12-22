"""Automatic notifications when shipment state changes (Phase 17)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.shipment import Shipment, ShipmentStatus
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.services.email_dispatch import send_email
from app.services.mobile_dispatch import send_mobile_by_preference
from app.services.notification_service import NotificationService
from app.services.qr_gen import try_tracking_qr_png
from app.services.shipment_notify_helpers import load_tenant, status_label
from app.services.tracking_notify import (
    build_shipment_status_update_email,
    build_shipment_status_update_mobile,
    normalize_customer_language,
    notification_body_preview,
    public_tracking_url,
    tenant_branding,
)

logger = logging.getLogger(__name__)

DEDUP_SECONDS = 90


def _preview(text: str, event_key: str) -> str:
    return notification_body_preview(f"[{event_key}] {text}")
_STAFF_NOTIFY_ROLES = frozenset(
    {
        UserRole.LOGISTICS_MANAGER,
        UserRole.MANUFACTURER,
        UserRole.ORG_ADMIN,
        UserRole.ADMIN,
    }
)


async def _recent_duplicate(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    shipment_id: UUID,
    channel: str,
    recipient: str,
    event_key: str,
) -> bool:
    since = datetime.now(timezone.utc) - timedelta(seconds=DEDUP_SECONDS)
    row = await db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.tenant_id == tenant_id,
            Notification.shipment_id == shipment_id,
            Notification.channel == channel,
            Notification.recipient == recipient,
            Notification.created_at >= since,
            Notification.body.ilike(f"%{event_key}%"),
        )
    )
    return int(row or 0) > 0


async def _notify_email_mobile(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    shipment: Shipment,
    customer_name: str,
    event_key: str,
    status_label: str,
    extra_line: str,
    language: str,
    branding,
) -> None:
    tracking = shipment.tracking_number
    url = public_tracking_url(tracking)
    email_to = (shipment.notification_email or "").strip()
    phone = (shipment.notification_phone_e164 or "").strip()

    if email_to:
        if not await _recent_duplicate(
            db,
            tenant_id=tenant_id,
            shipment_id=shipment.id,
            channel="email",
            recipient=email_to,
            event_key=event_key,
        ):
            qr_png = try_tracking_qr_png(url)
            subj, text, html = build_shipment_status_update_email(
                customer_name,
                tracking,
                status_label,
                extra_line,
                url,
                branding=branding,
                language=language,
                qr_available=qr_png is not None,
            )
            ns = NotificationService(db)
            now = datetime.now(timezone.utc)
            try:
                await send_email(
                    email_to,
                    subj,
                    text,
                    html_body=html,
                    inline_image=(qr_png, "tracking_qr") if qr_png else None,
                )
                await ns.record_notification(
                    tenant_id=tenant_id,
                    shipment_id=shipment.id,
                    channel="email",
                    recipient=email_to,
                    subject=subj,
                    body=_preview(text, event_key),
                    status="SENT",
                    sent_at=now,
                )
                await db.commit()
            except Exception as exc:
                logger.warning("Status email failed for %s: %s", tracking, exc)
                await ns.record_notification(
                    tenant_id=tenant_id,
                    shipment_id=shipment.id,
                    channel="email",
                    recipient=email_to,
                    subject=subj,
                    body=_preview(text, event_key),
                    status="FAILED",
                    error_message=str(exc)[:500],
                )
                await db.commit()

    if phone:
        if not await _recent_duplicate(
            db,
            tenant_id=tenant_id,
            shipment_id=shipment.id,
            channel="mobile",
            recipient=phone,
            event_key=event_key,
        ):
            body = build_shipment_status_update_mobile(
                tracking,
                status_label,
                extra_line,
                url,
                branding=branding,
                language=language,
            )
            ns = NotificationService(db)
            now = datetime.now(timezone.utc)
            try:
                pref = (shipment.mobile_notify_preference or "sms").lower()
                await send_mobile_by_preference(phone, body, preference=pref)
                await ns.record_notification(
                    tenant_id=tenant_id,
                    shipment_id=shipment.id,
                    channel="mobile",
                    recipient=phone,
                    body=_preview(body, event_key),
                    status="SENT",
                    sent_at=now,
                )
                await db.commit()
            except Exception as exc:
                logger.warning("Status mobile failed for %s: %s", tracking, exc)
                await ns.record_notification(
                    tenant_id=tenant_id,
                    shipment_id=shipment.id,
                    channel="mobile",
                    recipient=phone,
                    body=_preview(body, event_key),
                    status="FAILED",
                    error_message=str(exc)[:500],
                )
                await db.commit()


async def _notify_staff_in_app(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    shipment: Shipment,
    event_key: str,
    message: str,
    exclude_user_id: Optional[UUID] = None,
) -> None:
    rows = (
        await db.scalars(
            select(User).where(
                User.tenant_id == tenant_id,
                User.is_active.is_(True),
                User.role.in_(tuple(_STAFF_NOTIFY_ROLES)),
            )
        )
    ).all()
    ns = NotificationService(db)
    for user in rows:
        if exclude_user_id and user.id == exclude_user_id:
            continue
        recipient = user.email
        if await _recent_duplicate(
            db,
            tenant_id=tenant_id,
            shipment_id=shipment.id,
            channel="in_app",
            recipient=recipient,
            event_key=event_key,
        ):
            continue
        await ns.record_notification(
            tenant_id=tenant_id,
            shipment_id=shipment.id,
            user_id=user.id,
            channel="in_app",
            recipient=recipient,
            subject=f"Shipment {shipment.tracking_number}",
            body=_preview(message, event_key),
            status="SENT",
            sent_at=datetime.now(timezone.utc),
        )
    await db.commit()


async def _load_customer(db: AsyncSession, shipment: Shipment) -> Optional[User]:
    if not shipment.customer_id:
        return None
    return await db.get(User, shipment.customer_id)


async def notify_shipment_status_changed(
    db: AsyncSession,
    *,
    shipment: Shipment,
    old_status: ShipmentStatus,
    new_status: ShipmentStatus,
) -> None:
    if old_status == new_status:
        return
    try:
        await db.refresh(shipment)
    except Exception:
        pass
    customer = await _load_customer(db, shipment)
    name = (customer.full_name if customer else "Customer").strip() or "Customer"
    language = normalize_customer_language(user=customer, shipment=shipment)
    branding = tenant_branding(await load_tenant(db, shipment.tenant_id))
    st = status_label(shipment)
    event_key = f"status:{old_status.value}->{new_status.value}"
    extra = f"{old_status.value} → {new_status.value}"
    await _notify_email_mobile(
        db,
        tenant_id=shipment.tenant_id,
        shipment=shipment,
        customer_name=name,
        event_key=event_key,
        status_label=st,
        extra_line=extra,
        language=language,
        branding=branding,
    )
    await _notify_staff_in_app(
        db,
        tenant_id=shipment.tenant_id,
        shipment=shipment,
        event_key=event_key,
        message=f"Status update {shipment.tracking_number}: {extra}",
    )
    if shipment.driver_id:
        await _notify_driver(db, shipment, event_key, f"Shipment {shipment.tracking_number} is now {st}")


async def notify_driver_assigned(
    db: AsyncSession,
    *,
    shipment: Shipment,
    driver: User,
) -> None:
    event_key = f"driver:{driver.id}"
    st = status_label(shipment)
    customer = await _load_customer(db, shipment)
    name = (customer.full_name if customer else "Customer").strip() or "Customer"
    language = normalize_customer_language(user=customer, shipment=shipment)
    branding = tenant_branding(await load_tenant(db, shipment.tenant_id))
    extra = f"Driver: {driver.full_name or driver.email}"
    await _notify_email_mobile(
        db,
        tenant_id=shipment.tenant_id,
        shipment=shipment,
        customer_name=name,
        event_key=event_key,
        status_label=st,
        extra_line=extra,
        language=language,
        branding=branding,
    )
    await _notify_driver(
        db,
        shipment,
        event_key,
        f"You were assigned shipment {shipment.tracking_number}",
        driver=driver,
    )


async def notify_shipment_updated(
    db: AsyncSession,
    *,
    shipment: Shipment,
    changed_fields: dict[str, Any],
) -> None:
    if not changed_fields:
        return
    keys = ",".join(sorted(changed_fields.keys()))
    event_key = f"edit:{keys}"
    st = status_label(shipment)
    customer = await _load_customer(db, shipment)
    name = (customer.full_name if customer else "Customer").strip() or "Customer"
    language = normalize_customer_language(user=customer, shipment=shipment)
    branding = tenant_branding(await load_tenant(db, shipment.tenant_id))
    extra = f"Updated: {keys.replace('_', ' ')}"
    await _notify_email_mobile(
        db,
        tenant_id=shipment.tenant_id,
        shipment=shipment,
        customer_name=name,
        event_key=event_key,
        status_label=st,
        extra_line=extra,
        language=language,
        branding=branding,
    )
    await _notify_staff_in_app(
        db,
        tenant_id=shipment.tenant_id,
        shipment=shipment,
        event_key=event_key,
        message=f"Shipment {shipment.tracking_number} updated ({keys})",
    )


async def _notify_driver(
    db: AsyncSession,
    shipment: Shipment,
    event_key: str,
    message: str,
    driver: Optional[User] = None,
) -> None:
    if not shipment.driver_id and not driver:
        return
    if not driver:
        driver = await db.get(User, shipment.driver_id)
    if not driver or not driver.email:
        return
    if await _recent_duplicate(
        db,
        tenant_id=shipment.tenant_id,
        shipment_id=shipment.id,
        channel="in_app",
        recipient=driver.email,
        event_key=event_key,
    ):
        return
    ns = NotificationService(db)
    await ns.record_notification(
        tenant_id=shipment.tenant_id,
        shipment_id=shipment.id,
        user_id=driver.id,
        channel="in_app",
        recipient=driver.email,
        subject=f"Shipment {shipment.tracking_number}",
        body=_preview(message, event_key),
        status="SENT",
        sent_at=datetime.now(timezone.utc),
    )
    await db.commit()

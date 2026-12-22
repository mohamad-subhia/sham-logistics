"""Rebuild branded HTML/text for resending stored email notifications."""

from __future__ import annotations

import re
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shipment import Shipment
from app.models.tenant import Tenant
from app.models.user import User
from app.services.qr_gen import try_tracking_qr_png
from app.services.shipment_notify_helpers import load_tenant, loc_city, status_label
from app.services.tracking_notify import (
    build_location_update_email,
    build_shipment_created_email,
    build_shipment_status_update_email,
    build_tracking_email,
    normalize_customer_language,
    public_tracking_url,
    tenant_branding,
)

_EVENT_KEY_RE = re.compile(r"^\[([^\]]+)\]\s*", re.DOTALL)


def _parse_event_key(body: str) -> tuple[Optional[str], str]:
    m = _EVENT_KEY_RE.match(body or "")
    if not m:
        return None, body or ""
    return m.group(1), body[m.end() :].lstrip()


async def rebuild_email_for_notification(
    db: AsyncSession,
    *,
    shipment_id: Optional[UUID],
    tenant_id: UUID,
    recipient: str,
    subject: Optional[str],
    stored_body: str,
) -> tuple[str, str, Optional[tuple[bytes, str]]]:
    """
    Reconstruct (subject, text_body, html_body, optional inline QR) for email retry.

    Uses shipment + tenant context when available; falls back to stored plain text.
    """
    event_key, _ = _parse_event_key(stored_body)
    subj = subject or "Notification"

    shipment: Optional[Shipment] = None
    if shipment_id:
        shipment = await db.get(Shipment, shipment_id)

    tenant = await load_tenant(db, tenant_id)
    branding = tenant_branding(tenant)

    customer: Optional[User] = None
    if shipment and shipment.customer_id:
        customer = await db.get(User, shipment.customer_id)

    customer_name = (customer.full_name if customer else "Customer").strip() or "Customer"
    language = normalize_customer_language(user=customer, shipment=shipment)

    if shipment:
        tracking = shipment.tracking_number
        url = public_tracking_url(tracking)
        qr_png = try_tracking_qr_png(url)
        inline = (qr_png, "tracking_qr") if qr_png else None
        st = status_label(shipment)

        if event_key and event_key.startswith("status:"):
            parts = event_key.split(":", 1)[1]
            old_s, _, new_s = parts.partition("->")
            extra = f"{old_s.strip()} → {new_s.strip()}" if new_s else parts
            return (
                *build_shipment_status_update_email(
                    customer_name,
                    tracking,
                    st,
                    extra,
                    url,
                    branding=branding,
                    language=language,
                    qr_available=qr_png is not None,
                ),
                inline,
            )

        if event_key and event_key.startswith("edit:"):
            keys = event_key.split(":", 1)[-1]
            extra = f"Updated: {keys.replace('_', ' ')}"
            return (
                *build_shipment_status_update_email(
                    customer_name,
                    tracking,
                    st,
                    extra,
                    url,
                    branding=branding,
                    language=language,
                    qr_available=qr_png is not None,
                ),
                inline,
            )

        if event_key and event_key.startswith("driver:"):
            extra = "Driver assignment updated"
            return (
                *build_shipment_status_update_email(
                    customer_name,
                    tracking,
                    st,
                    extra,
                    url,
                    branding=branding,
                    language=language,
                    qr_available=qr_png is not None,
                ),
                inline,
            )

        subj_lower = (subject or "").lower()
        if "location" in subj_lower or "موقع" in (subject or ""):
            addr = ""
            if shipment.current_location and isinstance(shipment.current_location, dict):
                addr = str(shipment.current_location.get("address") or "")[:500]
            return (
                *build_location_update_email(
                    customer_name,
                    tracking,
                    st,
                    addr,
                    url,
                    branding=branding,
                    qr_available=qr_png is not None,
                    language=language,
                ),
                inline,
            )

        if "registered" in subj_lower or "تسجيل" in (subject or ""):
            origin = loc_city(shipment.origin)
            dest = loc_city(shipment.destination)
            return (
                *build_shipment_created_email(
                    customer_name,
                    tracking,
                    origin,
                    dest,
                    st,
                    url,
                    branding=branding,
                    qr_available=qr_png is not None,
                    language=language,
                ),
                inline,
            )

        return (
            *build_tracking_email(
                customer_name,
                tracking,
                url,
                branding=branding,
                qr_available=qr_png is not None,
                language=language,
            ),
            inline,
        )

    plain = stored_body or "Notification"
    html = (
        f'<html><body style="font-family:sans-serif;padding:16px">'
        f"<p>{plain}</p></body></html>"
    )
    return subj, plain, html, None

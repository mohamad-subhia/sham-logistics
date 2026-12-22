"""Automatic customer notifications when a shipment is created."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.shipment import Shipment
from app.models.tenant import Tenant
from app.models.user import User
from app.services.email_dispatch import send_email
from app.services.mobile_dispatch import send_mobile_by_preference
from app.services.notification_service import NotificationService
from app.services.qr_gen import try_tracking_qr_png
from app.services.tracking_notify import (
    build_shipment_created_email,
    build_shipment_created_mobile,
    normalize_customer_language,
    notification_body_preview,
    public_tracking_url,
    tenant_branding,
)

logger = logging.getLogger(__name__)


from app.services.shipment_notify_helpers import load_tenant, loc_city, status_label


async def notify_shipment_created_contacts(
    db: AsyncSession,
    *,
    shipment: Shipment,
    customer: User,
) -> None:
    """
    Persist `notifications` rows and attempt email / mobile per shipment contact fields.

    Uses ``shipment.notification_email`` / ``notification_phone_e164`` only (no fallback
    to the customer user's email/phone for this automatic step).

    Does not raise: failures are logged and stored as ``FAILED`` rows where applicable.
    Commits after each channel so one failure does not block the other.
    """
    try:
        # Ensure contact fields match what was persisted (avoids stale in-memory state).
        try:
            await db.refresh(shipment)
        except Exception as exc:
            logger.warning(
                "Shipment refresh before notify failed (non-fatal): %s", exc
            )

        tenant_id = shipment.tenant_id
        shipment_id = shipment.id
        user_id = customer.id

        origin_city = loc_city(
            shipment.origin if isinstance(shipment.origin, dict) else None
        )
        dest_city = loc_city(
            shipment.destination if isinstance(shipment.destination, dict) else None
        )
        st = status_label(shipment)
        name = (customer.full_name or "Customer").strip() or "Customer"
        tracking = shipment.tracking_number
        url = public_tracking_url(tracking)
        branding = tenant_branding(await load_tenant(db, tenant_id))
        language = normalize_customer_language(user=customer, shipment=shipment)

        email_to = (shipment.notification_email or "").strip()
        if email_to:

            async def _do_email() -> None:
                ns = NotificationService(db)
                qr_png = try_tracking_qr_png(url)
                subj, text, html = build_shipment_created_email(
                    name,
                    tracking,
                    origin_city,
                    dest_city,
                    st,
                    url,
                    branding=branding,
                    qr_available=qr_png is not None,
                    language=language,
                )
                now = datetime.now(timezone.utc)
                err_detail: Optional[str] = None
                sent_ok = False
                try:
                    if not settings.EMAIL_ENABLED:
                        err_detail = "EMAIL_ENABLED is false"
                    elif not settings.SMTP_HOST or not settings.EMAIL_FROM:
                        err_detail = "SMTP not configured (SMTP_HOST / EMAIL_FROM)"
                    else:
                        inline = (qr_png, "tracking_qr") if qr_png else None
                        sent_ok = await send_email(
                            email_to,
                            subj,
                            text,
                            html_body=html,
                            inline_image=inline,
                        )
                        if not sent_ok:
                            err_detail = (
                                "Email transport returned failure (check SMTP logs)"
                            )
                except Exception as e:
                    logger.exception(
                        "Shipment-created email notification failed for %s: %s",
                        tracking,
                        e,
                    )
                    err_detail = str(e)[:2000]

                await ns.record_notification(
                    tenant_id=tenant_id,
                    channel="email",
                    recipient=email_to,
                    subject=subj,
                    body=notification_body_preview(text),
                    status="SENT" if sent_ok else "FAILED",
                    shipment_id=shipment_id,
                    user_id=user_id,
                    error_message=None if sent_ok else (err_detail or "unknown_error"),
                    sent_at=now if sent_ok else None,
                )
                await db.commit()

            try:
                await _do_email()
            except Exception as e:
                logger.exception(
                    "Shipment-created email notification persistence failed: %s", e
                )
                try:
                    await db.rollback()
                except Exception:
                    pass

        phone = (shipment.notification_phone_e164 or "").strip()
        if phone:

            async def _do_mobile() -> None:
                ns = NotificationService(db)
                body = build_shipment_created_mobile(
                    tracking,
                    origin_city,
                    dest_city,
                    st,
                    url,
                    branding=branding,
                    language=language,
                )
                now = datetime.now(timezone.utc)
                err_detail: Optional[str] = None
                sent_ok = False
                channel_used = "none"
                mock_mode = (
                    settings.NOTIFICATION_MOBILE_DEV_MOCK
                    and settings.ENVIRONMENT == "development"
                )

                try:
                    if mock_mode:
                        pref = (
                            (shipment.mobile_notify_preference or "auto")
                            .strip()
                            .lower()
                        )
                        if pref not in ("auto", "whatsapp", "sms"):
                            pref = "auto"
                        channel_used = "sms" if pref == "sms" else "whatsapp"
                        sent_ok = True
                        logger.info(
                            "Shipment-created mobile dev mock (%s to %s) "
                            "— not calling Twilio",
                            channel_used,
                            phone,
                        )
                    elif not settings.WHATSAPP_ENABLED and not settings.SMS_ENABLED:
                        err_detail = (
                            "Neither WHATSAPP_ENABLED nor SMS_ENABLED "
                            "(and not NOTIFICATION_MOBILE_DEV_MOCK in development)"
                        )
                    else:
                        sent_ok, channel_used = await send_mobile_by_preference(
                            phone, body, shipment.mobile_notify_preference
                        )
                        if not sent_ok:
                            err_detail = (
                                "Mobile send failed (check Twilio / configuration)"
                            )
                except Exception as e:
                    logger.exception(
                        "Shipment-created mobile notification failed for %s: %s",
                        tracking,
                        e,
                    )
                    err_detail = str(e)[:2000]

                if sent_ok:
                    row_status = "MOCK_SENT" if mock_mode else "SENT"
                else:
                    row_status = "FAILED"

                store_channel = (
                    channel_used
                    if channel_used in ("whatsapp", "sms")
                    else "mobile"
                )

                await ns.record_notification(
                    tenant_id=tenant_id,
                    channel=store_channel,
                    recipient=phone,
                    subject=None,
                    body=notification_body_preview(body),
                    status=row_status,
                    shipment_id=shipment_id,
                    user_id=user_id,
                    error_message=None if sent_ok else (err_detail or "unknown_error"),
                    sent_at=now if sent_ok else None,
                )
                await db.commit()

            try:
                await _do_mobile()
            except Exception as e:
                logger.exception(
                    "Shipment-created mobile notification persistence failed: %s", e
                )
                try:
                    await db.rollback()
                except Exception:
                    pass

        if not email_to and not phone:
            logger.info(
                "Shipment-created notify skipped (no notification_email / "
                "notification_phone_e164 on shipment %s)",
                tracking,
            )
    except Exception:
        logger.exception(
            "notify_shipment_created_contacts failed unexpectedly for shipment %s",
            getattr(shipment, "tracking_number", "?"),
        )
        try:
            await db.rollback()
        except Exception:
            pass

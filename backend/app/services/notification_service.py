"""Persisted notifications tied to tenant (and optionally shipment / user)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.notification import Notification
from app.models.shipment import Shipment
from app.services.email_dispatch import send_email
from app.services.notification_email_rebuild import rebuild_email_for_notification
from app.services.mobile_dispatch import send_mobile_by_preference
from app.services.sms_dispatch import send_sms_text
from app.services.whatsapp_dispatch import send_whatsapp_text

logger = logging.getLogger(__name__)

RETRYABLE_CHANNELS = frozenset({"email", "whatsapp", "sms", "mobile"})
RETRY_DEDUP_SECONDS = 60


class NotificationRetryError(Exception):
    """Maps to HTTP errors in the notifications router."""

    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class NotificationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def record_notification(
        self,
        *,
        tenant_id: UUID,
        channel: str,
        recipient: str,
        body: str,
        status: str,
        shipment_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        subject: Optional[str] = None,
        error_message: Optional[str] = None,
        sent_at=None,
    ) -> Notification:
        n = Notification(
            id=uuid4(),
            tenant_id=tenant_id,
            shipment_id=shipment_id,
            user_id=user_id,
            channel=channel,
            recipient=recipient,
            subject=subject,
            body=body,
            status=status,
            error_message=error_message,
            sent_at=sent_at,
        )
        self.db.add(n)
        await self.db.flush()
        return n

    def _list_filters(
        self,
        tenant_id: UUID,
        *,
        status: Optional[str] = None,
        channel: Optional[str] = None,
        shipment_id: Optional[UUID] = None,
        tracking_number: Optional[str] = None,
    ) -> list:
        clauses = [Notification.tenant_id == tenant_id]
        if status:
            clauses.append(func.upper(Notification.status) == status.upper())
        if channel:
            clauses.append(func.lower(Notification.channel) == channel.lower())
        if shipment_id:
            clauses.append(Notification.shipment_id == shipment_id)
        if tracking_number:
            clauses.append(Shipment.tracking_number.ilike(f"%{tracking_number.strip()}%"))
        return clauses

    async def list_notifications(
        self,
        tenant_id: UUID,
        *,
        skip: int = 0,
        limit: int = 50,
        status: Optional[str] = None,
        channel: Optional[str] = None,
        shipment_id: Optional[UUID] = None,
        tracking_number: Optional[str] = None,
    ) -> tuple[list[tuple[Notification, Optional[str]]], int]:
        clauses = self._list_filters(
            tenant_id,
            status=status,
            channel=channel,
            shipment_id=shipment_id,
            tracking_number=tracking_number,
        )
        join_shipment = tracking_number is not None

        count_stmt = select(func.count()).select_from(Notification)
        if join_shipment:
            count_stmt = count_stmt.join(
                Shipment, Notification.shipment_id == Shipment.id
            )
        count_stmt = count_stmt.where(*clauses)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        stmt = (
            select(Notification, Shipment.tracking_number)
            .outerjoin(Shipment, Notification.shipment_id == Shipment.id)
            .where(*clauses)
            .order_by(Notification.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        rows = (await self.db.execute(stmt)).all()
        return [(row[0], row[1]) for row in rows], total

    async def get_notification(
        self,
        tenant_id: UUID,
        notification_id: UUID,
    ) -> Optional[tuple[Notification, Optional[str]]]:
        stmt = (
            select(Notification, Shipment.tracking_number)
            .outerjoin(Shipment, Notification.shipment_id == Shipment.id)
            .where(
                Notification.id == notification_id,
                Notification.tenant_id == tenant_id,
            )
        )
        row = (await self.db.execute(stmt)).first()
        if row is None:
            return None
        return row[0], row[1]

    async def notification_stats(self, tenant_id: UUID) -> dict[str, int]:
        stmt = (
            select(Notification.status, func.count())
            .where(Notification.tenant_id == tenant_id)
            .group_by(Notification.status)
        )
        rows = (await self.db.execute(stmt)).all()
        counts: dict[str, int] = {}
        for status_value, count in rows:
            key = (status_value or "").upper()
            counts[key] = int(count)
        total = sum(counts.values())
        return {
            "total": total,
            "failed": counts.get("FAILED", 0),
            "sent": counts.get("SENT", 0),
            "mock_sent": counts.get("MOCK_SENT", 0),
        }

    async def _recent_duplicate_retry(self, original: Notification) -> bool:
        """True if an identical resend was recorded within the dedup window."""
        since = datetime.now(timezone.utc) - timedelta(seconds=RETRY_DEDUP_SECONDS)
        stmt = (
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.tenant_id == original.tenant_id,
                Notification.id != original.id,
                Notification.recipient == original.recipient,
                Notification.channel == original.channel,
                Notification.body == original.body,
                Notification.created_at >= since,
            )
        )
        count = int((await self.db.execute(stmt)).scalar_one())
        return count > 0

    async def _shipment_mobile_preference(
        self, shipment_id: Optional[UUID]
    ) -> Optional[str]:
        if not shipment_id:
            return None
        stmt = select(Shipment.mobile_notify_preference).where(
            Shipment.id == shipment_id
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def _dispatch_retry_send(
        self,
        original: Notification,
        mobile_pref: Optional[str],
    ) -> tuple[bool, str, str, Optional[str]]:
        """
        Attempt resend. Returns (sent_ok, row_status, store_channel, error_detail).
        """
        channel = (original.channel or "").strip().lower()
        recipient = (original.recipient or "").strip()
        body = original.body or ""
        subject = original.subject
        mock_mode = (
            settings.NOTIFICATION_MOBILE_DEV_MOCK
            and settings.ENVIRONMENT == "development"
        )

        if channel == "email":
            if not settings.EMAIL_ENABLED:
                return False, "FAILED", "email", "EMAIL_ENABLED is false"
            if not settings.SMTP_HOST or not settings.EMAIL_FROM:
                return False, "FAILED", "email", "SMTP not configured"
            try:
                subj, text_body, html_body, inline = await rebuild_email_for_notification(
                    self.db,
                    shipment_id=original.shipment_id,
                    tenant_id=original.tenant_id,
                    recipient=recipient,
                    subject=subject,
                    stored_body=body,
                )
                if settings.ENABLE_ASYNC_TASKS:
                    # Queue in worker for non-blocking retries under load.
                    from app.tasks.notification_tasks import send_email_task

                    send_email_task.delay(recipient, subj, text_body, html_body)
                    return True, "QUEUED", "email", None
                sent_ok = await send_email(
                    recipient,
                    subj,
                    text_body,
                    html_body=html_body,
                    inline_image=inline,
                )
                if not sent_ok:
                    return (
                        False,
                        "FAILED",
                        "email",
                        "Email transport returned failure",
                    )
                return True, "SENT", "email", None
            except Exception as exc:
                logger.exception("Notification retry email failed: %s", exc)
                return False, "FAILED", "email", str(exc)[:2000]

        if channel == "whatsapp":
            if mock_mode:
                return True, "MOCK_SENT", "whatsapp", None
            if not settings.WHATSAPP_ENABLED:
                return False, "FAILED", "whatsapp", "WHATSAPP_ENABLED is false"
            try:
                sent_ok = await send_whatsapp_text(recipient, body)
                if not sent_ok:
                    return False, "FAILED", "whatsapp", "WhatsApp send failed"
                return True, "SENT", "whatsapp", None
            except Exception as exc:
                logger.exception("Notification retry WhatsApp failed: %s", exc)
                return False, "FAILED", "whatsapp", str(exc)[:2000]

        if channel == "sms":
            if mock_mode:
                return True, "MOCK_SENT", "sms", None
            if not settings.SMS_ENABLED:
                return False, "FAILED", "sms", "SMS_ENABLED is false"
            try:
                sent_ok = await send_sms_text(recipient, body)
                if not sent_ok:
                    return False, "FAILED", "sms", "SMS send failed"
                return True, "SENT", "sms", None
            except Exception as exc:
                logger.exception("Notification retry SMS failed: %s", exc)
                return False, "FAILED", "sms", str(exc)[:2000]

        if channel == "mobile":
            try:
                if mock_mode:
                    pref = (mobile_pref or "auto").strip().lower()
                    if pref not in ("auto", "whatsapp", "sms"):
                        pref = "auto"
                    store = "sms" if pref == "sms" else "whatsapp"
                    return True, "MOCK_SENT", store, None
                if not settings.WHATSAPP_ENABLED and not settings.SMS_ENABLED:
                    return (
                        False,
                        "FAILED",
                        "mobile",
                        "Mobile channels are not enabled",
                    )
                sent_ok, channel_used = await send_mobile_by_preference(
                    recipient, body, mobile_pref
                )
                store = (
                    channel_used
                    if channel_used in ("whatsapp", "sms")
                    else "mobile"
                )
                if not sent_ok:
                    return False, "FAILED", store, "Mobile send failed"
                return True, "SENT", store, None
            except Exception as exc:
                logger.exception("Notification retry mobile failed: %s", exc)
                return False, "FAILED", "mobile", str(exc)[:2000]

        raise NotificationRetryError(
            400,
            f"Unsupported notification channel: {channel or 'unknown'}",
        )

    async def retry_failed_notification(
        self,
        tenant_id: UUID,
        notification_id: UUID,
    ) -> tuple[Notification, Optional[str]]:
        """
        Resend a FAILED notification by creating a new history row.
        The original FAILED row is left unchanged.
        """
        row = await self.get_notification(tenant_id, notification_id)
        if row is None:
            raise NotificationRetryError(404, "Notification not found")

        original, tracking_number = row
        status = (original.status or "").strip().upper()
        if status == "SENT":
            raise NotificationRetryError(
                409, "Only failed notifications can be retried."
            )
        if status == "MOCK_SENT":
            raise NotificationRetryError(
                409, "Only failed notifications can be retried."
            )
        if status != "FAILED":
            raise NotificationRetryError(
                409, "Only failed notifications can be retried."
            )

        recipient = (original.recipient or "").strip()
        channel = (original.channel or "").strip().lower()
        body = (original.body or "").strip()

        if not recipient or not channel:
            raise NotificationRetryError(
                400, "Notification is missing recipient or channel."
            )
        if not body:
            raise NotificationRetryError(400, "Notification body is empty.")
        if channel not in RETRYABLE_CHANNELS:
            raise NotificationRetryError(
                400,
                f"Unsupported notification channel: {channel}",
            )

        if await self._recent_duplicate_retry(original):
            raise NotificationRetryError(
                429,
                "A retry for this notification was sent recently. Please wait before trying again.",
            )

        mobile_pref = await self._shipment_mobile_preference(original.shipment_id)
        sent_ok, row_status, store_channel, err_detail = await self._dispatch_retry_send(
            original, mobile_pref
        )
        now = datetime.now(timezone.utc)

        retry_row = await self.record_notification(
            tenant_id=tenant_id,
            channel=store_channel,
            recipient=recipient,
            subject=original.subject,
            body=original.body,
            status=row_status,
            shipment_id=original.shipment_id,
            user_id=original.user_id,
            error_message=None if sent_ok else (err_detail or "unknown_error"),
            sent_at=now if sent_ok else None,
        )
        await self.db.commit()
        await self.db.refresh(retry_row)
        return retry_row, tracking_number

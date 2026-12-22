"""Async SMTP email sending (optional — enable via EMAIL_ENABLED)."""

from email.message import EmailMessage
import logging
from typing import Optional

import aiosmtplib

from app.core.config import settings
from app.services.tracking_branded import QR_CID

logger = logging.getLogger(__name__)


async def send_email(
    to: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
    *,
    inline_image: Optional[tuple[bytes, str]] = None,
) -> bool:
    """
    Send a single email. Returns True on success.

    Configure SMTP_* and EMAIL_ENABLED=true in environment.
    """
    if not settings.EMAIL_ENABLED:
        logger.warning("Email skipped: EMAIL_ENABLED is false")
        return False
    if not settings.SMTP_HOST or not settings.EMAIL_FROM:
        logger.warning("Email skipped: SMTP not configured")
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = (
        f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>"
        if settings.EMAIL_FROM_NAME
        else settings.EMAIL_FROM
    )
    msg["To"] = to
    msg.set_content(text_body, subtype="plain", charset="utf-8")
    if html_body:
        msg.add_alternative(html_body, subtype="html", charset="utf-8")
        if inline_image:
            png_bytes, cid = inline_image
            cid_name = (cid or QR_CID).strip() or QR_CID
            try:
                html_part = msg.get_payload()[-1]
                html_part.add_related(png_bytes, "image", "png", cid=cid_name)
            except Exception:
                logger.exception(
                    "Failed to attach inline QR image (email will send without QR)"
                )

    try:
        if settings.SMTP_USE_SSL:
            await aiosmtplib.send(
                msg,
                hostname=settings.smtp_host,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER or None,
                password=settings.SMTP_PASSWORD or None,
                use_tls=True,
                start_tls=False,
            )
        else:
            await aiosmtplib.send(
                msg,
                hostname=settings.smtp_host,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER or None,
                password=settings.SMTP_PASSWORD or None,
                use_tls=False,
                start_tls=settings.SMTP_USE_TLS,
            )
        logger.info("Email sent to %s — %s", to, subject)
        return True
    except Exception as e:
        logger.exception("Failed to send email to %s: %s", to, e)
        return False

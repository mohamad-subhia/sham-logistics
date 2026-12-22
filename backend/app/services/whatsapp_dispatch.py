"""WhatsApp outbound via Twilio (optional — WHATSAPP_ENABLED + TWILIO_*)."""

import base64
import logging
from urllib.parse import urlencode

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _normalize_whatsapp_to(to_e164: str) -> str:
    """Ensure Twilio 'whatsapp:+...' format."""
    t = to_e164.strip()
    if t.startswith("whatsapp:"):
        return t
    if not t.startswith("+"):
        raise ValueError("Phone must be E.164 with +, e.g. +963933123456")
    return f"whatsapp:{t}"


async def send_whatsapp_text(to_e164: str, body: str) -> bool:
    """
    Send a WhatsApp text. Requires Twilio WhatsApp sender and approved recipient
    (sandbox or production WABA).
    """
    if not settings.WHATSAPP_ENABLED:
        logger.warning("WhatsApp skipped: WHATSAPP_ENABLED is false")
        return False
    if not all(
        [
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN,
            settings.TWILIO_WHATSAPP_FROM,
        ]
    ):
        logger.warning("WhatsApp skipped: Twilio not fully configured")
        return False

    try:
        to = _normalize_whatsapp_to(to_e164)
    except ValueError as e:
        logger.warning("WhatsApp invalid destination: %s", e)
        return False

    frm = settings.TWILIO_WHATSAPP_FROM.strip()
    if not frm.startswith("whatsapp:"):
        frm = f"whatsapp:{frm}" if frm.startswith("+") else frm

    url = (
        f"https://api.twilio.com/2010-04-01/Accounts/"
        f"{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    )
    auth = base64.b64encode(
        f"{settings.TWILIO_ACCOUNT_SID}:{settings.TWILIO_AUTH_TOKEN}".encode()
    ).decode()

    data = urlencode({"To": to, "From": frm, "Body": body})

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                url,
                content=data,
                headers={
                    "Authorization": f"Basic {auth}",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
        if r.status_code >= 400:
            logger.error("Twilio WhatsApp error %s: %s", r.status_code, r.text)
            return False
        logger.info("WhatsApp sent to %s", to)
        return True
    except Exception as e:
        logger.exception("WhatsApp send failed: %s", e)
        return False

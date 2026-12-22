"""SMS outbound via Twilio (optional — SMS_ENABLED + TWILIO_SMS_FROM)."""

import base64
import logging
from urllib.parse import urlencode

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _normalize_sms_to(to_e164: str) -> str:
    t = to_e164.strip()
    if t.startswith("whatsapp:"):
        t = t.replace("whatsapp:", "")
    if not t.startswith("+"):
        raise ValueError("Phone must be E.164 with +")
    return t


async def send_sms_text(to_e164: str, body: str) -> bool:
    if not settings.SMS_ENABLED:
        logger.warning("SMS skipped: SMS_ENABLED is false")
        return False
    if not all(
        [
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN,
            settings.TWILIO_SMS_FROM,
        ]
    ):
        logger.warning("SMS skipped: Twilio SMS not fully configured")
        return False
    try:
        to = _normalize_sms_to(to_e164)
    except ValueError as e:
        logger.warning("SMS invalid destination: %s", e)
        return False

    frm = settings.TWILIO_SMS_FROM.strip()
    if frm.startswith("whatsapp:"):
        frm = frm.replace("whatsapp:", "")

    url = (
        f"https://api.twilio.com/2010-04-01/Accounts/"
        f"{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    )
    auth = base64.b64encode(
        f"{settings.TWILIO_ACCOUNT_SID}:{settings.TWILIO_AUTH_TOKEN}".encode()
    ).decode()

    data = urlencode({"To": to, "From": frm, "Body": body[:1600]})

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
            logger.error("Twilio SMS error %s: %s", r.status_code, r.text)
            return False
        logger.info("SMS sent to %s", to)
        return True
    except Exception as e:
        logger.exception("SMS send failed: %s", e)
        return False

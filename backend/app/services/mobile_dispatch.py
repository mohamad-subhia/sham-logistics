"""Send WhatsApp or SMS per shipment preference (Twilio)."""

import logging

from app.core.config import settings
from app.services.sms_dispatch import send_sms_text
from app.services.whatsapp_dispatch import send_whatsapp_text

logger = logging.getLogger(__name__)


async def send_mobile_by_preference(
    phone_e164: str, body: str, preference: str | None
) -> tuple[bool, str]:
    """
    preference: auto | whatsapp | sms | None (treated as auto).
    Returns (ok, channel) where channel is whatsapp|sms|none.
    """
    if settings.NOTIFICATION_MOBILE_DEV_MOCK and settings.ENVIRONMENT == "development":
        pref = (preference or "auto").strip().lower()
        if pref not in ("auto", "whatsapp", "sms"):
            pref = "auto"
        ch = "sms" if pref == "sms" else "whatsapp"
        snippet = body if len(body) <= 140 else body[:137] + "..."
        logger.info(
            "NOTIFICATION_MOBILE_DEV_MOCK: simulating %s to %s — %s",
            ch,
            phone_e164,
            snippet,
        )
        return True, ch

    pref = (preference or "auto").strip().lower()
    if pref not in ("auto", "whatsapp", "sms"):
        pref = "auto"

    if pref == "whatsapp":
        ok = await send_whatsapp_text(phone_e164, body)
        return ok, "whatsapp" if ok else "none"

    if pref == "sms":
        ok = await send_sms_text(phone_e164, body)
        return ok, "sms" if ok else "none"

    # auto: prefer WhatsApp when enabled, else SMS
    if settings.WHATSAPP_ENABLED:
        ok = await send_whatsapp_text(phone_e164, body)
        if ok:
            return True, "whatsapp"
    if settings.SMS_ENABLED:
        ok = await send_sms_text(phone_e164, body)
        if ok:
            return True, "sms"
    return False, "none"

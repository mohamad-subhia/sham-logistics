"""Generate PNG QR codes for tracking URLs."""

import io
import logging
from typing import Optional

import qrcode

logger = logging.getLogger(__name__)


def try_tracking_qr_png(url: str, box_size: int = 8, border: int = 2) -> Optional[bytes]:
    """Return PNG bytes or None — never raises (notification send must continue)."""
    try:
        return tracking_url_to_png(url, box_size=box_size, border=border)
    except Exception:
        logger.exception("QR generation failed for tracking URL (server-side only)")
        return None


def tracking_url_to_png(url: str, box_size: int = 8, border: int = 2) -> bytes:
    """Return PNG bytes encoding the given URL."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

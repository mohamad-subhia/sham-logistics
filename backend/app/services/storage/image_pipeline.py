"""Generate WebP image variants (thumb / medium / original)."""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from uuid import UUID

from PIL import Image, ImageOps

from app.services.storage.storage_paths import image_variant_keys

logger = logging.getLogger(__name__)

THUMB_SIZE = 150
MEDIUM_SIZE = 600
WEBP_QUALITY = 82


@dataclass
class ImageVariants:
    original: bytes
    medium: bytes
    thumb: bytes
    content_type: str = "image/webp"
    keys: dict[str, str] | None = None


def _to_webp(img: Image.Image, max_edge: int | None = None) -> bytes:
    work = ImageOps.exif_transpose(img)
    if work.mode not in ("RGB", "RGBA"):
        work = work.convert("RGBA" if "A" in work.mode else "RGB")
    if max_edge:
        work.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    save_kwargs: dict = {"format": "WEBP", "quality": WEBP_QUALITY, "method": 4}
    if work.mode == "RGBA":
        work.save(buf, **save_kwargs)
    else:
        work.convert("RGB").save(buf, **save_kwargs)
    return buf.getvalue()


def process_image_bytes(data: bytes, entity_id: UUID) -> ImageVariants:
    """Build three WebP variants from raw upload bytes."""
    try:
        img = Image.open(io.BytesIO(data))
    except Exception as exc:
        logger.warning("Image decode failed for %s: %s", entity_id, exc)
        raise ValueError("Invalid image data") from exc

    original_bytes = _to_webp(img, max_edge=None)
    medium_bytes = _to_webp(img.copy(), max_edge=MEDIUM_SIZE)
    thumb_bytes = _to_webp(img.copy(), max_edge=THUMB_SIZE)
    keys = image_variant_keys(entity_id, ".webp")
    return ImageVariants(
        original=original_bytes,
        medium=medium_bytes,
        thumb=thumb_bytes,
        keys=keys,
    )


def is_processable_image(content_type: str) -> bool:
    ct = (content_type or "").split(";")[0].strip().lower()
    return ct.startswith("image/") and ct != "image/svg+xml"

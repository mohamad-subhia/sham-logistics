"""Tenant-scoped R2 key builders and path validation."""

from __future__ import annotations

import re
from uuid import UUID

from app.services.storage.file_storage_service import FileType

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.I,
)

ImageVariant = str  # "original" | "thumb" | "medium"


def image_variant_key(entity_id: UUID, variant: ImageVariant, ext: str = "webp") -> str:
    ext = ext if ext.startswith(".") else f".{ext}"
    return f"images/{entity_id}/{variant}{ext}"


def image_variant_keys(entity_id: UUID, ext: str = "webp") -> dict[str, str]:
    return {
        "original": image_variant_key(entity_id, "original", ext),
        "medium": image_variant_key(entity_id, "medium", ext),
        "thumb": image_variant_key(entity_id, "thumb", ext),
    }


def company_logo_key(company_id: UUID, ext: str = "webp") -> str:
    ext = ext if ext.startswith(".") else f".{ext}"
    return f"companies/{company_id}/logo{ext}"


def user_profile_key(user_id: UUID, ext: str = "webp") -> str:
    ext = ext if ext.startswith(".") else f".{ext}"
    return f"users/{user_id}/profile{ext}"


def shipment_image_base(shipment_id: UUID, file_id: UUID) -> str:
    return f"shipments/{shipment_id}/images/{file_id}"


def export_key(tenant_id: UUID, file_id: UUID, filename: str) -> str:
    safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", filename)[:200]
    return f"exports/{tenant_id}/{file_id}_{safe}"


def video_key(tenant_id: UUID, file_id: UUID, ext: str) -> str:
    ext = ext if ext.startswith(".") else f".{ext}"
    return f"videos/{tenant_id}/{file_id}{ext}"


def product_image_entity(tenant_id: UUID, file_id: UUID) -> UUID:
    """Product images use file_id as image entity folder."""
    return file_id


def image_entity_id_from_storage_key(storage_key: str) -> UUID:
    """Parse ``images/{entity_id}/...`` keys used by the image pipeline."""
    parts = storage_key.strip("/").split("/")
    if len(parts) >= 2 and parts[0] == "images" and _UUID_RE.match(parts[1]):
        return UUID(parts[1])
    raise ValueError(f"Not an image variant storage key: {storage_key}")


def extract_tenant_from_key(storage_key: str) -> UUID | None:
    """Best-effort tenant id from storage key prefix."""
    parts = storage_key.strip("/").split("/")
    if len(parts) >= 2 and parts[0] == "companies" and _UUID_RE.match(parts[1]):
        return UUID(parts[1])
    if len(parts) >= 2 and parts[0] == "exports" and _UUID_RE.match(parts[1]):
        return UUID(parts[1])
    if len(parts) >= 2 and parts[0] == "videos" and _UUID_RE.match(parts[1]):
        return UUID(parts[1])
    if len(parts) >= 2 and parts[0] == "assets" and parts[1] == "products":
        if len(parts) >= 3 and _UUID_RE.match(parts[2]):
            return UUID(parts[2])
    return None


def key_belongs_to_tenant(storage_key: str, tenant_id: UUID) -> bool:
    tid = extract_tenant_from_key(storage_key)
    if tid is not None:
        return tid == tenant_id
    if storage_key.startswith(f"images/{tenant_id}/"):
        return True
    if storage_key.startswith(f"companies/{tenant_id}/"):
        return True
    if storage_key.startswith(f"exports/{tenant_id}/"):
        return True
    if storage_key.startswith(f"videos/{tenant_id}/"):
        return True
    if storage_key.startswith(f"assets/products/{tenant_id}/"):
        return True
    return False


def requires_signed_access(file_type: FileType) -> bool:
    """Sensitive assets must not use long-lived public CDN URLs."""
    return file_type in (
        FileType.SHIPMENT_IMAGE,
        FileType.EXPORT_DOCUMENT,
        FileType.VIDEO,
    )


def allows_immutable_cdn(file_type: FileType) -> bool:
    return file_type in (
        FileType.COMPANY_LOGO,
        FileType.PROFILE_IMAGE,
        FileType.PRODUCT_IMAGE,
        FileType.ASSET,
    )

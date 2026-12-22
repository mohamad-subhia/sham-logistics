"""Tenant logo storage on Cloudflare R2 (replaces local disk uploads)."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import HTTPException, UploadFile, status

from app.services.storage.file_storage_service import FileType, file_storage

logger = logging.getLogger(__name__)


def public_logo_url(tenant_id: UUID) -> str:
    """Stable CDN URL for the tenant logo (image pipeline layout)."""
    return file_storage.cdn_public_url(f"images/{tenant_id}/medium.webp")


def normalize_tenant_logo_url(
    tenant_id: UUID, logo_url: str | None
) -> str | None:
    """Map legacy API redirect URLs to the R2 CDN path."""
    if not logo_url or not isinstance(logo_url, str):
        return logo_url
    trimmed = logo_url.strip()
    if not trimmed:
        return None
    if f"/public/tenant-logos/{tenant_id}" in trimmed:
        return public_logo_url(tenant_id)
    if trimmed.startswith("signed://"):
        return trimmed
    return trimmed


async def save_tenant_logo(tenant_id: UUID, file: UploadFile) -> str:
    """Upload company logo to R2 and return the CDN URL for ``tenants.logo_url``."""
    try:
        _storage_key, url, _size = await file_storage.upload(
            file,
            FileType.COMPANY_LOGO,
            tenant_id=tenant_id,
            company_id=tenant_id,
            is_public=True,
        )
        return url
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Logo upload failed for tenant %s", tenant_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Logo upload failed",
        ) from exc


def logo_storage_path(tenant_id: UUID):
    """Legacy local-disk lookup — deprecated; returns None (logos are on R2)."""
    return None


def resolve_logo_content_type(path) -> str:
    return "image/png"

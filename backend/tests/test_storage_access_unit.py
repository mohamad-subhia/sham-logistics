"""Unit tests for storage access policy and signed URL expiry."""

from uuid import uuid4

import pytest

from app.services.storage.access_policy import StorageAction, StorageAccessPolicy
from app.services.storage.file_storage_service import FileType
from app.services.storage.signed_url_service import SignedUrlService
from app.services.storage.storage_paths import (
    image_variant_keys,
    key_belongs_to_tenant,
    requires_signed_access,
)


def test_key_belongs_to_tenant() -> None:
    tid = uuid4()
    assert key_belongs_to_tenant(f"companies/{tid}/logo.webp", tid)
    assert not key_belongs_to_tenant(f"companies/{uuid4()}/logo.webp", tid)


def test_image_variant_keys() -> None:
    eid = uuid4()
    keys = image_variant_keys(eid)
    assert keys["thumb"].endswith("/thumb.webp")
    assert keys["medium"].endswith("/medium.webp")


def test_sensitive_types_require_signed() -> None:
    assert requires_signed_access(FileType.SHIPMENT_IMAGE)
    assert not requires_signed_access(FileType.COMPANY_LOGO)


def test_signed_url_expiry_clamp(monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "R2_SIGNED_URL_EXPIRY_SECONDS", 600)
    monkeypatch.setattr(settings, "R2_SIGNED_URL_MIN_EXPIRY_SECONDS", 300)
    monkeypatch.setattr(settings, "R2_SIGNED_URL_MAX_EXPIRY_SECONDS", 900)
    svc = SignedUrlService()
    assert svc.clamp_expiry(None) == 600
    assert svc.clamp_expiry(100) == 300
    assert svc.clamp_expiry(2000) == 900

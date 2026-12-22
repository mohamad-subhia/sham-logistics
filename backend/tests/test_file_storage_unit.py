"""Unit tests for R2 storage key layout and validation (no live R2 calls)."""

from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.services.storage.file_storage_service import FileStorageService, FileType


@pytest.fixture
def storage() -> FileStorageService:
    return FileStorageService()


def test_build_profile_key(storage: FileStorageService) -> None:
    uid = uuid4()
    key = storage.build_storage_key(
        FileType.PROFILE_IMAGE, user_id=uid, ext=".jpg"
    )
    assert key == f"users/{uid}/profile.jpg"


def test_build_company_logo_key(storage: FileStorageService) -> None:
    tid = uuid4()
    key = storage.build_storage_key(
        FileType.COMPANY_LOGO, company_id=tid, ext=".png"
    )
    assert key == f"companies/{tid}/logo.png"


def test_public_url_uses_cdn_base(storage: FileStorageService, monkeypatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "R2_PUBLIC_CDN_BASE_URL", "https://cdn.example.com")
    url = storage.public_url("companies/x/logo.png")
    assert url == "https://cdn.example.com/companies/x/logo.png"


def test_is_public_key(storage: FileStorageService) -> None:
    assert storage.is_public_key("companies/abc/logo.png")
    assert not storage.is_public_key("exports/abc/report.pdf")


@pytest.mark.asyncio
async def test_rejects_oversized_payload(storage: FileStorageService) -> None:
    class FakeUpload:
        content_type = "image/png"
        filename = "big.png"

        async def read(self):
            return b"x" * (3 * 1024 * 1024)

    with pytest.raises(HTTPException) as exc:
        await storage.read_upload(FakeUpload(), FileType.PROFILE_IMAGE)
    assert exc.value.status_code == 400

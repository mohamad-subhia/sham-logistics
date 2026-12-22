"""Upload, validate, and resolve CDN URLs for tenant-scoped files on Cloudflare R2."""

from __future__ import annotations

import asyncio
import logging
import mimetypes
import re
import uuid
from enum import Enum
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.services.storage.r2_client import get_r2_client, is_r2_configured

logger = logging.getLogger(__name__)

_LOCAL_FALLBACK_ROOT = Path(
    __file__).resolve().parents[3] / "uploads" / "r2-fallback"

_SAFE_NAME = re.compile(r"[^a-zA-Z0-9._-]+")


class FileType(str, Enum):
    PROFILE_IMAGE = "profile_image"
    COMPANY_LOGO = "company_logo"
    SHIPMENT_IMAGE = "shipment_image"
    PRODUCT_IMAGE = "product_image"
    VIDEO = "video"
    EXPORT_DOCUMENT = "export_document"
    ASSET = "asset"


_IMAGE_TYPES = frozenset(
    {"image/png", "image/jpeg", "image/webp", "image/gif", "image/svg+xml"}
)
_VIDEO_TYPES = frozenset(
    {"video/mp4", "video/webm", "video/quicktime", "video/x-msvideo"}
)
_EXPORT_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-excel",
        "text/csv",
    }
)

_LIMITS: dict[FileType, int] = {
    FileType.PROFILE_IMAGE: 2 * 1024 * 1024,
    FileType.COMPANY_LOGO: 2 * 1024 * 1024,
    FileType.SHIPMENT_IMAGE: 8 * 1024 * 1024,
    FileType.PRODUCT_IMAGE: 8 * 1024 * 1024,
    FileType.VIDEO: 200 * 1024 * 1024,
    FileType.EXPORT_DOCUMENT: 25 * 1024 * 1024,
    FileType.ASSET: 10 * 1024 * 1024,
}

_EXT_BY_TYPE: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
    "video/x-msvideo": ".avi",
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.ms-excel": ".xls",
    "text/csv": ".csv",
}


def _normalize_content_type(raw: str | None) -> str:
    return (raw or "application/octet-stream").split(";")[0].strip().lower()


def _allowed_types(file_type: FileType) -> frozenset[str]:
    if file_type in (FileType.PROFILE_IMAGE, FileType.COMPANY_LOGO, FileType.SHIPMENT_IMAGE, FileType.PRODUCT_IMAGE):
        return _IMAGE_TYPES
    if file_type == FileType.VIDEO:
        return _VIDEO_TYPES
    if file_type == FileType.EXPORT_DOCUMENT:
        return _EXPORT_TYPES
    return _IMAGE_TYPES | _VIDEO_TYPES | _EXPORT_TYPES


def _sanitize_filename(name: str | None) -> str:
    base = (name or "file").split("/")[-1].split("\\")[-1]
    cleaned = _SAFE_NAME.sub("_", base).strip("._") or "file"
    return cleaned[:200]


class FileStorageService:
    """S3-compatible storage with optional local fallback when R2 is not configured."""

    def cdn_base_url(self) -> str:
        custom = (settings.R2_PUBLIC_CDN_BASE_URL or "").strip().rstrip("/")
        if custom:
            return custom
        backend = (settings.PUBLIC_BACKEND_URL or "http://localhost:8000").rstrip("/")
        return f"{backend}/api/v1/files/cdn"

    def public_url(self, storage_key: str) -> str:
        return self.cdn_public_url(storage_key)

    def cdn_public_url(self, storage_key: str) -> str:
        return f"{self.cdn_base_url()}/{storage_key.lstrip('/')}"

    def build_storage_key(
        self,
        file_type: FileType,
        *,
        user_id: UUID | None = None,
        company_id: UUID | None = None,
        shipment_id: UUID | None = None,
        tenant_id: UUID | None = None,
        ext: str,
        original_filename: str | None = None,
    ) -> str:
        ext = ext if ext.startswith(".") else f".{ext}"
        file_id = uuid.uuid4()

        if file_type == FileType.PROFILE_IMAGE:
            if not user_id:
                raise ValueError("user_id required for profile images")
            return f"users/{user_id}/profile{ext}"

        if file_type == FileType.COMPANY_LOGO:
            cid = company_id or tenant_id
            if not cid:
                raise ValueError("company_id required for company logos")
            return f"companies/{cid}/logo{ext}"

        if file_type == FileType.SHIPMENT_IMAGE:
            if not shipment_id:
                raise ValueError("shipment_id required")
            return f"shipments/{shipment_id}/images/{file_id}{ext}"

        if file_type == FileType.PRODUCT_IMAGE:
            tid = tenant_id or company_id
            if not tid:
                raise ValueError("tenant_id required for product images")
            return f"assets/products/{tid}/{file_id}{ext}"

        if file_type == FileType.VIDEO:
            tid = tenant_id or company_id
            if not tid:
                raise ValueError("tenant_id required for videos")
            return f"videos/{tid}/{file_id}{ext}"

        if file_type == FileType.EXPORT_DOCUMENT:
            tid = tenant_id or company_id
            if not tid:
                raise ValueError("tenant_id required for exports")
            safe = _sanitize_filename(original_filename)
            return f"exports/{tid}/{file_id}_{safe}"

        if file_type == FileType.ASSET:
            safe = _sanitize_filename(original_filename)
            return f"assets/{file_id}_{safe}"

        raise ValueError(f"Unsupported file type: {file_type}")

    async def read_upload(self, file: UploadFile, file_type: FileType) -> tuple[bytes, str]:
        content_type = _normalize_content_type(file.content_type)
        allowed = _allowed_types(file_type)
        if content_type not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type: {content_type}",
            )

        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="Empty file")

        max_bytes = _LIMITS[file_type]
        if len(data) > max_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"File too large (max {max_bytes // (1024 * 1024)} MB)",
            )
        return data, content_type

    def _ext_for(self, content_type: str, filename: str | None) -> str:
        if content_type in _EXT_BY_TYPE:
            return _EXT_BY_TYPE[content_type]
        if filename:
            guessed = mimetypes.guess_extension(content_type)
            if guessed:
                return guessed
            suffix = Path(filename).suffix
            if suffix:
                return suffix.lower()
        return ".bin"

    async def upload(
        self,
        file: UploadFile,
        file_type: FileType,
        *,
        tenant_id: UUID,
        user_id: UUID | None = None,
        company_id: UUID | None = None,
        shipment_id: UUID | None = None,
        is_public: bool = True,
    ) -> tuple[str, str, int]:
        """Upload bytes to R2 (or local fallback). Returns (storage_key, cdn_url, size)."""
        data, content_type = await self.read_upload(file, file_type)
        ext = self._ext_for(content_type, file.filename)
        storage_key = self.build_storage_key(
            file_type,
            user_id=user_id,
            company_id=company_id or tenant_id,
            shipment_id=shipment_id,
            tenant_id=tenant_id,
            ext=ext,
            original_filename=file.filename,
        )

        if is_r2_configured():
            await asyncio.to_thread(
                self._put_object_r2,
                storage_key,
                data,
                content_type,
                immutable=is_public,
                private=not is_public,
            )
        else:
            await asyncio.to_thread(
                self._put_object_local,
                storage_key,
                data,
            )

        url = self.public_url(storage_key)
        return storage_key, url, len(data)

    def _cache_control(self, *, immutable: bool, private: bool = False) -> str:
        if private:
            return settings.R2_CACHE_CONTROL_PRIVATE
        if immutable:
            return settings.R2_CACHE_CONTROL_IMMUTABLE
        return "public, max-age=86400"

    def _put_object_r2(
        self,
        key: str,
        data: bytes,
        content_type: str,
        *,
        immutable: bool = False,
        private: bool = False,
    ) -> None:
        client = get_r2_client()
        client.put_object(
            Bucket=settings.R2_BUCKET,
            Key=key,
            Body=data,
            ContentType=content_type,
            CacheControl=self._cache_control(immutable=immutable, private=private),
        )

    async def put_bytes(
        self,
        key: str,
        data: bytes,
        content_type: str,
        *,
        immutable: bool = False,
        private: bool = False,
    ) -> None:
        if is_r2_configured():
            await asyncio.to_thread(
                self._put_object_r2,
                key,
                data,
                content_type,
                immutable=immutable,
                private=private,
            )
        else:
            await asyncio.to_thread(self._put_object_local, key, data)

    async def upload_image_variants(
        self,
        variant_keys: dict[str, str],
        variants: "ImageVariants",
        *,
        immutable: bool = True,
        private: bool = False,
    ) -> int:
        from app.services.storage.image_pipeline import ImageVariants

        total = 0
        payload = {
            "original": variants.original,
            "medium": variants.medium,
            "thumb": variants.thumb,
        }
        for name, data in payload.items():
            key = variant_keys.get(name)
            if not key:
                continue
            await self.put_bytes(
                key,
                data,
                variants.content_type,
                immutable=immutable,
                private=private,
            )
            total += len(data)
        return total

    def _put_object_local(self, key: str, data: bytes) -> None:
        dest = _LOCAL_FALLBACK_ROOT / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        logger.warning(
            "R2 not configured — stored file locally at %s (dev only)", dest
        )

    async def delete_object(self, storage_key: str) -> None:
        if is_r2_configured():
            await asyncio.to_thread(self._delete_r2, storage_key)
        else:
            path = _LOCAL_FALLBACK_ROOT / storage_key
            if path.is_file():
                path.unlink()

    def _delete_r2(self, key: str) -> None:
        client = get_r2_client()
        client.delete_object(Bucket=settings.R2_BUCKET, Key=key)

    def get_object_bytes(self, storage_key: str) -> tuple[bytes, str]:
        """Read object for CDN proxy fallback."""
        if is_r2_configured():
            client = get_r2_client()
            resp = client.get_object(Bucket=settings.R2_BUCKET, Key=storage_key)
            body: bytes = resp["Body"].read()
            content_type = resp.get("ContentType") or "application/octet-stream"
            return body, content_type
        path = _LOCAL_FALLBACK_ROOT / storage_key
        if not path.is_file():
            raise FileNotFoundError(storage_key)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return path.read_bytes(), content_type

    def generate_presigned_get_url(
        self, storage_key: str, *, expires_in: int | None = None
    ) -> str:
        expiry = expires_in or settings.R2_SIGNED_URL_EXPIRY_SECONDS
        if not is_r2_configured():
            return self.cdn_public_url(storage_key)
        client = get_r2_client()
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.R2_BUCKET, "Key": storage_key},
            ExpiresIn=expiry,
        )

    def generate_presigned_url(self, storage_key: str, *, expires_in: int = 3600) -> str:
        return self.generate_presigned_get_url(storage_key, expires_in=expires_in)

    def generate_presigned_put_url(
        self,
        storage_key: str,
        *,
        content_type: str,
        expires_in: int | None = None,
    ) -> str:
        expiry = expires_in or settings.R2_DIRECT_UPLOAD_EXPIRY_SECONDS
        if not is_r2_configured():
            raise RuntimeError("R2 required for direct upload")
        client = get_r2_client()
        return client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": settings.R2_BUCKET,
                "Key": storage_key,
                "ContentType": content_type,
            },
            ExpiresIn=expiry,
        )

    def object_exists(self, storage_key: str) -> bool:
        if not is_r2_configured():
            path = _LOCAL_FALLBACK_ROOT / storage_key
            return path.is_file()
        client = get_r2_client()
        try:
            from botocore.exceptions import ClientError

            client.head_object(Bucket=settings.R2_BUCKET, Key=storage_key)
            return True
        except ClientError:
            return False

    def is_public_key(self, storage_key: str) -> bool:
        """Keys allowed via unauthenticated CDN proxy fallback (dev only)."""
        key = storage_key.lstrip("/")
        if key.startswith("exports/") or key.startswith("videos/"):
            return False
        if key.startswith("shipments/"):
            return False
        public_prefixes = ("companies/", "assets/", "users/", "images/")
        return any(key.startswith(p) for p in public_prefixes)


file_storage = FileStorageService()

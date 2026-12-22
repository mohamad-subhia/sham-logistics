"""Signed GET URLs with tenant-scoped permission checks."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.stored_file import StoredFile
from app.models.user import User
from app.services.storage import observability
from app.services.storage.access_policy import StorageAccessPolicy, StorageAction
from app.services.storage.file_storage_service import FileType, file_storage


class SignedUrlService:
    def __init__(self, policy: StorageAccessPolicy | None = None) -> None:
        self._policy = policy or StorageAccessPolicy()

    @property
    def default_expiry(self) -> int:
        return settings.R2_SIGNED_URL_EXPIRY_SECONDS

    @property
    def min_expiry(self) -> int:
        return settings.R2_SIGNED_URL_MIN_EXPIRY_SECONDS

    @property
    def max_expiry(self) -> int:
        return settings.R2_SIGNED_URL_MAX_EXPIRY_SECONDS

    def clamp_expiry(self, requested: int | None) -> int:
        if requested is None:
            return self.default_expiry
        return max(self.min_expiry, min(requested, self.max_expiry))

    async def generate_signed_url(
        self,
        db: AsyncSession,
        user: User,
        file_row: StoredFile,
        *,
        storage_key: str,
        expires_in: int | None = None,
        variant: str | None = None,
    ) -> tuple[str, int]:
        await self._policy.assert_file_access(db, user, file_row, StorageAction.SIGN)
        expiry = self.clamp_expiry(expires_in)
        url = file_storage.generate_presigned_get_url(storage_key, expires_in=expiry)
        observability.log_signed_url_generated(
            tenant_id=file_row.tenant_id,
            user_id=user.id,
            file_id=file_row.id,
            storage_key=storage_key,
            variant=variant,
            expires_in=expiry,
        )
        return url, expiry

    async def resolve_access_url(
        self,
        db: AsyncSession,
        user: User,
        file_row: StoredFile,
        *,
        variant: str = "original",
        expires_in: int | None = None,
        variant_keys: dict[str, str] | None = None,
    ) -> tuple[str, int, str]:
        """Return (url, expires_in, resolved_key) for the requested variant."""
        await self._policy.assert_file_access(db, user, file_row, StorageAction.READ)
        keys = variant_keys or {}
        storage_key = keys.get(variant) or file_row.storage_key
        if not storage_key:
            raise HTTPException(status_code=404, detail="Variant not found")

        try:
            file_type = FileType(file_row.file_type)
        except ValueError:
            file_type = FileType.ASSET

        from app.services.storage.storage_paths import (
            allows_immutable_cdn,
            requires_signed_access,
        )

        if requires_signed_access(file_type) or not file_row.is_public:
            url, expiry = await self.generate_signed_url(
                db,
                user,
                file_row,
                storage_key=storage_key,
                expires_in=expires_in,
                variant=variant,
            )
            observability.log_download_signed(
                tenant_id=file_row.tenant_id,
                user_id=user.id,
                file_id=file_row.id,
                variant=variant,
            )
            return url, expiry, storage_key

        if allows_immutable_cdn(file_type) and settings.R2_PUBLIC_CDN_BASE_URL:
            url = file_storage.cdn_public_url(storage_key)
            return url, 0, storage_key

        url, expiry = await self.generate_signed_url(
            db,
            user,
            file_row,
            storage_key=storage_key,
            expires_in=expires_in,
            variant=variant,
        )
        return url, expiry, storage_key


signed_url_service = SignedUrlService()

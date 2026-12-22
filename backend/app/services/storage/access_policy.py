"""Multi-tenant access control for storage operations."""

from __future__ import annotations

from enum import Enum
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stored_file import StoredFile
from app.models.user import User, UserRole
from app.services.shipment_service import ShipmentService
from app.services.storage import observability
from app.services.storage.file_storage_service import FileType
from app.services.storage.storage_paths import key_belongs_to_tenant


class StorageAction(str, Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    SIGN = "sign"


_PLATFORM_ROLES = frozenset(
    {UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN, UserRole.SALES_MANAGER}
)


class StorageAccessPolicy:
    """Enforce tenant isolation before upload, download, or signing."""

    async def assert_file_access(
        self,
        db: AsyncSession,
        user: User,
        file_row: StoredFile,
        action: StorageAction,
    ) -> None:
        if user.tenant_id is None and user.role not in _PLATFORM_ROLES:
            observability.log_access_denied(
                user_id=user.id,
                file_id=file_row.id,
                action=action.value,
                reason="no_tenant",
            )
            raise HTTPException(status_code=403, detail="Forbidden")

        if user.role in _PLATFORM_ROLES:
            return

        if file_row.tenant_id != user.tenant_id:
            observability.log_access_denied(
                tenant_id=user.tenant_id,
                user_id=user.id,
                file_id=file_row.id,
                action=action.value,
                reason="tenant_mismatch",
            )
            raise HTTPException(status_code=403, detail="Forbidden")

        if file_row.shipment_id:
            svc = ShipmentService(db)
            shipment = await svc.get_shipment(file_row.shipment_id, user.tenant_id)
            if not shipment:
                observability.log_access_denied(
                    tenant_id=user.tenant_id,
                    user_id=user.id,
                    file_id=file_row.id,
                    action=action.value,
                    reason="shipment_not_found",
                )
                raise HTTPException(status_code=403, detail="Forbidden")

        if file_row.user_id and file_row.file_type == FileType.PROFILE_IMAGE.value:
            if action == StorageAction.READ:
                return
            if file_row.user_id != user.id and user.role not in (
                UserRole.ADMIN,
                UserRole.ORG_ADMIN,
            ):
                observability.log_access_denied(
                    tenant_id=user.tenant_id,
                    user_id=user.id,
                    file_id=file_row.id,
                    action=action.value,
                    reason="profile_owner",
                )
                raise HTTPException(status_code=403, detail="Forbidden")

    def assert_storage_key_scope(
        self,
        user: User,
        storage_key: str,
        *,
        tenant_id: UUID,
        file_type: FileType,
        shipment_id: UUID | None = None,
    ) -> None:
        if user.role in _PLATFORM_ROLES:
            return
        if user.tenant_id != tenant_id:
            raise HTTPException(status_code=403, detail="Forbidden")

        # Image pipeline keys: images/{entity_id}/{variant}.webp
        if file_type == FileType.PROFILE_IMAGE:
            if not storage_key.startswith(f"images/{user.id}/"):
                observability.log_access_denied(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    action=StorageAction.WRITE.value,
                    reason="profile_key_scope",
                    storage_key=storage_key,
                )
                raise HTTPException(status_code=403, detail="Forbidden")
            return

        if file_type == FileType.COMPANY_LOGO:
            if not storage_key.startswith(f"images/{tenant_id}/"):
                observability.log_access_denied(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    action=StorageAction.WRITE.value,
                    reason="logo_key_scope",
                    storage_key=storage_key,
                )
                raise HTTPException(status_code=403, detail="Forbidden")
            return

        if file_type in (FileType.SHIPMENT_IMAGE, FileType.PRODUCT_IMAGE):
            if not storage_key.startswith("images/"):
                observability.log_access_denied(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    action=StorageAction.WRITE.value,
                    reason="image_key_scope",
                    storage_key=storage_key,
                )
                raise HTTPException(status_code=403, detail="Invalid storage path")
            if file_type == FileType.SHIPMENT_IMAGE and shipment_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="shipment_id required",
                )
            return

        if not key_belongs_to_tenant(storage_key, tenant_id):
            observability.log_access_denied(
                tenant_id=tenant_id,
                user_id=user.id,
                action=StorageAction.WRITE.value,
                reason="key_scope",
                storage_key=storage_key,
            )
            raise HTTPException(status_code=403, detail="Invalid storage path")


storage_access_policy = StorageAccessPolicy()

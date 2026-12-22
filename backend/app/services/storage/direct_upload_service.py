"""Presigned PUT upload sessions for direct browser → R2 uploads."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.file_upload_session import FileUploadSession
from app.models.user import User
from app.services.storage import observability
from app.services.storage.access_policy import storage_access_policy, StorageAction
from app.services.storage.file_storage_service import FileType, file_storage
from app.services.storage.storage_paths import (
    export_key,
    image_variant_key,
    image_variant_keys,
    video_key,
)


class DirectUploadService:
    async def create_session(
        self,
        db: AsyncSession,
        user: User,
        *,
        tenant_id: UUID,
        file_type: FileType,
        content_type: str,
        original_filename: str | None,
        shipment_id: UUID | None = None,
        file_id: UUID | None = None,
    ) -> tuple[FileUploadSession, str, dict]:
        """Create DB session and return (session, presigned_put_url, fields)."""
        stored_file_id = uuid.uuid4()
        if file_type == FileType.PROFILE_IMAGE:
            image_entity_id = user.id
        elif file_type == FileType.COMPANY_LOGO:
            image_entity_id = tenant_id
        else:
            image_entity_id = file_id or stored_file_id
        ext = file_storage._ext_for(content_type, original_filename)

        if file_type == FileType.PROFILE_IMAGE:
            storage_key = image_variant_keys(image_entity_id, ".webp")["original"]
        elif file_type == FileType.COMPANY_LOGO:
            storage_key = image_variant_keys(image_entity_id, ".webp")["original"]
        elif file_type == FileType.SHIPMENT_IMAGE:
            if not shipment_id:
                raise HTTPException(400, detail="shipment_id required")
            storage_key = image_variant_key(image_entity_id, "original", ".webp")
        elif file_type == FileType.PRODUCT_IMAGE:
            storage_key = image_variant_key(image_entity_id, "original", ".webp")
        elif file_type == FileType.VIDEO:
            storage_key = video_key(tenant_id, image_entity_id, ext)
        elif file_type == FileType.EXPORT_DOCUMENT:
            storage_key = export_key(
                tenant_id, image_entity_id, original_filename or "export"
            )
        else:
            storage_key = f"assets/{tenant_id}/{image_entity_id}{ext}"

        storage_access_policy.assert_storage_key_scope(
            user,
            storage_key,
            tenant_id=tenant_id,
            file_type=file_type,
            shipment_id=shipment_id,
        )

        expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=settings.R2_DIRECT_UPLOAD_EXPIRY_SECONDS
        )
        session = FileUploadSession(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            user_id=user.id,
            file_type=file_type.value,
            storage_key=storage_key,
            content_type=content_type.split(";")[0].strip().lower(),
            original_filename=original_filename,
            shipment_id=shipment_id,
            pending_file_id=stored_file_id,
            expires_at=expires_at,
        )
        db.add(session)
        await db.flush()

        put_url = file_storage.generate_presigned_put_url(
            storage_key,
            content_type=session.content_type,
            expires_in=settings.R2_DIRECT_UPLOAD_EXPIRY_SECONDS,
        )
        observability.log_signed_url_generated(
            tenant_id=tenant_id,
            user_id=user.id,
            file_id=stored_file_id,
            storage_key=storage_key,
            upload_session_id=str(session.id),
        )
        return session, put_url, {
            "method": "PUT",
            "url": put_url,
            "headers": {"Content-Type": session.content_type},
        }

    async def get_session(
        self, db: AsyncSession, session_id: UUID, tenant_id: UUID
    ) -> FileUploadSession | None:
        result = await db.execute(
            select(FileUploadSession).where(
                FileUploadSession.id == session_id,
                FileUploadSession.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def assert_session_valid(self, session: FileUploadSession) -> None:
        if session.completed_at is not None:
            raise HTTPException(status_code=400, detail="Session already completed")
        if session.expires_at < datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="Upload session expired")
        if not file_storage.object_exists(session.storage_key):
            raise HTTPException(
                status_code=400,
                detail="Object not found in storage; upload to R2 first",
            )


direct_upload_service = DirectUploadService()

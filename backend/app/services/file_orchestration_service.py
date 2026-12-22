"""Orchestrate uploads, image processing, versioning, and metadata."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, UploadFile
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.file_upload_session import FileUploadSession
from app.models.file_version import FileVersion
from app.models.stored_file import StoredFile
from app.models.user import User
from app.services.storage import observability
from app.services.storage.file_storage_service import FileType, file_storage
from app.services.storage.image_pipeline import is_processable_image, process_image_bytes
from app.services.storage.storage_paths import (
    allows_immutable_cdn,
    image_variant_keys,
    requires_signed_access,
)
from app.services import stored_file_service


def _logical_file_url(
    file_id: UUID,
    *,
    is_public: bool,
    variant_keys: dict[str, str] | None = None,
    version: int | None = None,
) -> str:
    if is_public:
        key = (variant_keys or {}).get("medium") or f"images/{file_id}/medium.webp"
        url = file_storage.cdn_public_url(key)
        if version is not None:
            return f"{url}?v={version}"
        return url
    return f"signed://{file_id}"


def user_avatar_cdn_url(stored: StoredFile) -> str:
    """Public CDN URL for ``users.avatar_url`` (cache-busted on re-upload)."""
    keys = stored.variant_keys or {}
    key = keys.get("medium") or stored.storage_key
    version = getattr(stored, "version_count", None) or 1
    return _logical_file_url(
        stored.id,
        is_public=True,
        variant_keys=keys,
        version=version,
    )


async def _find_existing_stored_file(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    file_type: FileType,
    stored_file_id: UUID,
    user_id: UUID | None,
    company_id: UUID | None,
) -> StoredFile | None:
    row = await db.get(StoredFile, stored_file_id)
    if row:
        return row
    if file_type == FileType.PROFILE_IMAGE and user_id:
        return await db.scalar(
            select(StoredFile).where(
                StoredFile.tenant_id == tenant_id,
                StoredFile.user_id == user_id,
                StoredFile.file_type == file_type.value,
            )
        )
    if file_type == FileType.COMPANY_LOGO and company_id:
        return await db.scalar(
            select(StoredFile).where(
                StoredFile.tenant_id == tenant_id,
                StoredFile.company_id == company_id,
                StoredFile.file_type == file_type.value,
            )
        )
    return None


async def ingest_image_upload(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user: User,
    file_type: FileType,
    data: bytes,
    content_type: str,
    original_filename: str | None,
    image_entity_id: UUID,
    stored_file_id: UUID | None = None,
    user_id: UUID | None = None,
    company_id: UUID | None = None,
    shipment_id: UUID | None = None,
    existing_file: StoredFile | None = None,
) -> tuple[StoredFile, FileVersion]:
    if not is_processable_image(content_type):
        raise HTTPException(400, detail="Expected an image file")

    file_row_id = stored_file_id or uuid.uuid4()
    if existing_file is None:
        existing_file = await _find_existing_stored_file(
            db,
            tenant_id=tenant_id,
            file_type=file_type,
            stored_file_id=file_row_id,
            user_id=user_id,
            company_id=company_id,
        )

    try:
        variants = process_image_bytes(data, image_entity_id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc

    keys = variants.keys or image_variant_keys(image_entity_id, ".webp")
    is_public = not requires_signed_access(file_type)
    immutable = allows_immutable_cdn(file_type)

    await file_storage.upload_image_variants(
        keys,
        variants,
        immutable=immutable,
        private=not is_public,
    )

    if existing_file:
        stored = existing_file
        version_number = stored.version_count + 1
        await db.execute(
            update(FileVersion)
            .where(FileVersion.stored_file_id == stored.id)
            .values(is_active=False)
        )
    else:
        stored = StoredFile(
            id=file_row_id,
            tenant_id=tenant_id,
            user_id=user_id,
            company_id=company_id,
            shipment_id=shipment_id,
            storage_key=keys["original"],
            file_url=_logical_file_url(
                file_row_id, is_public=is_public, variant_keys=keys
            ),
            file_type=file_type.value,
            content_type=variants.content_type,
            file_size=len(variants.original),
            original_filename=original_filename,
            is_public=is_public,
            version_count=1,
            variant_keys=keys,
        )
        db.add(stored)
        await db.flush()
        version_number = 1

    version = FileVersion(
        stored_file_id=stored.id,
        version_number=version_number,
        storage_key=keys["original"],
        variant_keys=keys,
        content_type=variants.content_type,
        file_size=len(variants.original),
        is_active=True,
        created_by_user_id=user.id,
    )
    db.add(version)
    await db.flush()

    stored.storage_key = keys["original"]
    stored.variant_keys = keys
    stored.file_size = len(variants.original)
    stored.content_type = variants.content_type
    stored.version_count = version_number
    stored.active_version_id = version.id
    stored.file_url = _logical_file_url(
        stored.id,
        is_public=is_public,
        variant_keys=keys,
        version=version_number,
    )

    observability.log_upload_success(
        tenant_id=tenant_id,
        user_id=user.id,
        file_id=stored.id,
        file_type=file_type.value,
        version=version_number,
    )
    return stored, version


async def complete_upload_session(
    db: AsyncSession,
    session: FileUploadSession,
    user: User,
) -> StoredFile:
    from app.services.storage.storage_paths import image_entity_id_from_storage_key

    await db.refresh(session)
    file_type = FileType(session.file_type)
    tenant_id = session.tenant_id
    stored_file_id = session.pending_file_id

    if is_processable_image(session.content_type):
        data, _ = file_storage.get_object_bytes(session.storage_key)
        try:
            image_entity_id = image_entity_id_from_storage_key(session.storage_key)
        except ValueError:
            image_entity_id = stored_file_id
        stored, _ = await ingest_image_upload(
            db,
            tenant_id=tenant_id,
            user=user,
            file_type=file_type,
            data=data,
            content_type=session.content_type,
            original_filename=session.original_filename,
            image_entity_id=image_entity_id,
            stored_file_id=stored_file_id,
            user_id=user.id if file_type == FileType.PROFILE_IMAGE else None,
            company_id=tenant_id if file_type == FileType.COMPANY_LOGO else None,
            shipment_id=session.shipment_id,
        )
    else:
        is_public = not requires_signed_access(file_type)
        size = 0
        try:
            data, ct = file_storage.get_object_bytes(session.storage_key)
            size = len(data)
        except FileNotFoundError:
            raise HTTPException(400, detail="Upload not found in storage")

        stored = StoredFile(
            id=stored_file_id,
            tenant_id=tenant_id,
            user_id=user.id,
            shipment_id=session.shipment_id,
            storage_key=session.storage_key,
            file_url=_logical_file_url(stored_file_id, is_public=is_public),
            file_type=file_type.value,
            content_type=session.content_type,
            file_size=size,
            original_filename=session.original_filename,
            is_public=is_public,
        )
        db.add(stored)
        version = FileVersion(
            stored_file_id=stored.id,
            version_number=1,
            storage_key=session.storage_key,
            variant_keys=None,
            content_type=session.content_type,
            file_size=size,
            is_active=True,
            created_by_user_id=user.id,
        )
        db.add(version)
        await db.flush()
        stored.active_version_id = version.id

    session.completed_at = datetime.now(timezone.utc)
    return stored


async def activate_file_version(
    db: AsyncSession,
    stored: StoredFile,
    version: FileVersion,
) -> StoredFile:
    await db.execute(
        update(FileVersion)
        .where(FileVersion.stored_file_id == stored.id)
        .values(is_active=False)
    )
    version.is_active = True
    stored.active_version_id = version.id
    stored.storage_key = version.storage_key
    stored.variant_keys = version.variant_keys
    stored.file_size = version.file_size
    stored.content_type = version.content_type
    stored.version_count = version.version_number
    return stored


async def list_versions(
    db: AsyncSession, stored_file_id: UUID
) -> list[FileVersion]:
    result = await db.execute(
        select(FileVersion)
        .where(FileVersion.stored_file_id == stored_file_id)
        .order_by(FileVersion.version_number.desc())
    )
    return list(result.scalars().all())

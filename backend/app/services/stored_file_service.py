"""Persist and query ``stored_files`` rows after R2 uploads."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stored_file import StoredFile
from app.services.storage.file_storage_service import FileType


async def create_stored_file(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    storage_key: str,
    file_url: str,
    file_type: FileType,
    content_type: str,
    file_size: int,
    user_id: UUID | None = None,
    company_id: UUID | None = None,
    shipment_id: UUID | None = None,
    original_filename: str | None = None,
    is_public: bool = True,
) -> StoredFile:
    row = StoredFile(
        tenant_id=tenant_id,
        user_id=user_id,
        company_id=company_id,
        shipment_id=shipment_id,
        storage_key=storage_key,
        file_url=file_url,
        file_type=file_type.value,
        content_type=content_type,
        file_size=file_size,
        original_filename=original_filename,
        is_public=is_public,
    )
    db.add(row)
    await db.flush()
    return row


async def get_stored_file(
    db: AsyncSession,
    file_id: UUID,
    tenant_id: UUID,
) -> StoredFile | None:
    result = await db.execute(
        select(StoredFile).where(
            StoredFile.id == file_id,
            StoredFile.tenant_id == tenant_id,
        )
    )
    return result.scalar_one_or_none()


async def list_shipment_files(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    shipment_id: UUID,
    file_type: FileType | None = None,
) -> list[StoredFile]:
    q = select(StoredFile).where(
        StoredFile.tenant_id == tenant_id,
        StoredFile.shipment_id == shipment_id,
    )
    if file_type:
        q = q.where(StoredFile.file_type == file_type.value)
    q = q.order_by(StoredFile.created_at.desc())
    result = await db.execute(q)
    return list(result.scalars().all())


async def delete_stored_file_row(
    db: AsyncSession,
    row: StoredFile,
) -> None:
    await db.execute(delete(StoredFile).where(StoredFile.id == row.id))


async def delete_by_storage_key_prefix(
    db: AsyncSession,
    tenant_id: UUID,
    storage_key_prefix: str,
) -> int:
    """Remove metadata rows whose storage key starts with *prefix* (e.g. company logo replace)."""
    result = await db.execute(
        select(StoredFile).where(
            StoredFile.tenant_id == tenant_id,
            StoredFile.storage_key.startswith(storage_key_prefix),
        )
    )
    rows = list(result.scalars().all())
    for row in rows:
        await db.delete(row)
    return len(rows)

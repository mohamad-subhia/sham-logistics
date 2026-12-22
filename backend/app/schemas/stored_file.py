"""API schemas for stored file metadata."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class StoredFileResponse(BaseModel):
    file_id: UUID = Field(..., description="Primary key (same as id)")
    id: UUID
    tenant_id: UUID
    user_id: Optional[UUID] = None
    company_id: Optional[UUID] = None
    shipment_id: Optional[UUID] = None
    file_url: str
    storage_key: str
    file_type: str
    content_type: str
    file_size: int
    original_filename: Optional[str] = None
    is_public: bool
    version_count: int = 1
    variant_keys: Optional[dict[str, str]] = None
    created_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_row(cls, row) -> "StoredFileResponse":
        return cls(
            file_id=row.id,
            id=row.id,
            tenant_id=row.tenant_id,
            user_id=row.user_id,
            company_id=row.company_id,
            shipment_id=row.shipment_id,
            file_url=row.file_url,
            storage_key=row.storage_key,
            file_type=row.file_type,
            content_type=row.content_type,
            file_size=row.file_size,
            original_filename=row.original_filename,
            is_public=row.is_public,
            version_count=getattr(row, "version_count", 1) or 1,
            variant_keys=getattr(row, "variant_keys", None),
            created_at=row.created_at,
        )


class StoredFileListResponse(BaseModel):
    items: list[StoredFileResponse]
    total: int


class FileAccessResponse(BaseModel):
    url: str
    expires_in: int
    variant: str
    storage_key: str


class UploadSessionCreateRequest(BaseModel):
    file_type: str
    content_type: str
    original_filename: Optional[str] = None
    shipment_id: Optional[UUID] = None


class UploadSessionResponse(BaseModel):
    session_id: UUID
    upload_url: str
    method: str = "PUT"
    headers: dict[str, str]
    storage_key: str
    pending_file_id: UUID
    expires_at: datetime


class UploadSessionCompleteResponse(BaseModel):
    file: StoredFileResponse


class FileVersionResponse(BaseModel):
    id: UUID
    version_number: int
    storage_key: str
    variant_keys: Optional[dict[str, str]] = None
    content_type: str
    file_size: int
    is_active: bool
    created_at: datetime
    created_by_user_id: Optional[UUID] = None

    model_config = {"from_attributes": True}


class FileVersionListResponse(BaseModel):
    items: list[FileVersionResponse]
    total: int

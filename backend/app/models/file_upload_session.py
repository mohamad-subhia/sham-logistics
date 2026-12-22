"""Pending direct-to-R2 upload sessions."""

from sqlalchemy import Column, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID

from app.models.base import BaseModel, TenantMixin


class FileUploadSession(BaseModel, TenantMixin):
    __tablename__ = "file_upload_sessions"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_type = Column(String(64), nullable=False)
    storage_key = Column(String(512), nullable=False)
    content_type = Column(String(128), nullable=False)
    original_filename = Column(String(255), nullable=True)
    shipment_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    pending_file_id = Column(UUID(as_uuid=True), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

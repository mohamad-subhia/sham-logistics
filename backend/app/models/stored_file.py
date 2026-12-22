"""PostgreSQL metadata for objects stored in Cloudflare R2."""

from sqlalchemy import BigInteger, Boolean, Column, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.database import Base
from app.models.base import BaseModel, TenantMixin


class StoredFile(BaseModel, TenantMixin):
    __tablename__ = "stored_files"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    company_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    file_url = Column(String(1024), nullable=False)
    storage_key = Column(String(512), nullable=False, unique=True, index=True)
    file_type = Column(String(64), nullable=False, index=True)
    content_type = Column(String(128), nullable=False)
    file_size = Column(BigInteger, nullable=False, default=0)
    original_filename = Column(String(255), nullable=True)
    is_public = Column(Boolean, nullable=False, default=True)
    active_version_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "file_versions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_stored_files_active_version",
        ),
        nullable=True,
    )
    version_count = Column(Integer, nullable=False, default=1)
    variant_keys = Column(JSONB, nullable=True)

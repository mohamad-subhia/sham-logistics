"""Version history for stored files."""

from sqlalchemy import BigInteger, Boolean, Column, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.database import Base
from app.models.base import BaseModel


class FileVersion(BaseModel):
    __tablename__ = "file_versions"

    stored_file_id = Column(
        UUID(as_uuid=True),
        ForeignKey("stored_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number = Column(Integer, nullable=False)
    storage_key = Column(String(512), nullable=False)
    variant_keys = Column(JSONB, nullable=True)
    content_type = Column(String(128), nullable=False)
    file_size = Column(BigInteger, nullable=False, default=0)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

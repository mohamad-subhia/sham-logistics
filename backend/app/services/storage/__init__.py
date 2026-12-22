"""Object storage (Cloudflare R2) abstraction."""

from app.services.storage.file_storage_service import (
    FileStorageService,
    FileType,
    file_storage,
)

__all__ = ["FileStorageService", "FileType", "file_storage"]

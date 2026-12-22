"""Structured logging for R2 storage operations."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

logger = logging.getLogger("sham.storage")


def _base(
    event: str,
    *,
    tenant_id: UUID | str | None = None,
    user_id: UUID | str | None = None,
    file_id: UUID | str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"storage_event": event}
    if tenant_id is not None:
        payload["tenant_id"] = str(tenant_id)
    if user_id is not None:
        payload["user_id"] = str(user_id)
    if file_id is not None:
        payload["file_id"] = str(file_id)
    payload.update(extra)
    return payload


def log_upload_success(**kwargs: Any) -> None:
    logger.info("storage_upload_success", extra=_base("upload_success", **kwargs))


def log_upload_failure(**kwargs: Any) -> None:
    logger.warning("storage_upload_failure", extra=_base("upload_failure", **kwargs))


def log_download_signed(**kwargs: Any) -> None:
    logger.info("storage_signed_download", extra=_base("signed_download", **kwargs))


def log_signed_url_generated(**kwargs: Any) -> None:
    logger.info("storage_signed_url", extra=_base("signed_url_generated", **kwargs))


def log_access_denied(**kwargs: Any) -> None:
    logger.warning("storage_access_denied", extra=_base("access_denied", **kwargs))


def log_version_activated(**kwargs: Any) -> None:
    logger.info("storage_version_activated", extra=_base("version_activated", **kwargs))

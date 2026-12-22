"""Notification list/detail API schemas."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field

_BODY_PREVIEW_LEN = 200
_BODY_DETAIL_MAX_LEN = 4000
_ERROR_MAX_LEN = 500

_SECRET_PATTERN = re.compile(
    r"(secret|password|api[_-]?key|bearer\s|authorization:|smtp_|twilio_|stripe_|"
    r"access_token|refresh_token|credential)",
    re.IGNORECASE,
)
_TOKEN_LIKE_PATTERN = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")
_TRACE_PATTERN = re.compile(r"(traceback|stack trace|file \"|line \d+,)", re.IGNORECASE)


def body_preview(text: Optional[str], *, max_len: int = _BODY_PREVIEW_LEN) -> Optional[str]:
    if not text:
        return None
    stripped = text.strip()
    if not stripped:
        return None
    if len(stripped) <= max_len:
        return stripped
    return stripped[:max_len] + "…"


def sanitize_notification_error(message: Optional[str]) -> Optional[str]:
    """Strip provider dumps, stack traces, and token-like strings from stored errors."""
    if not message:
        return None
    text = message.strip()
    if not text:
        return None
    if (
        _SECRET_PATTERN.search(text)
        or _TRACE_PATTERN.search(text)
        or _TOKEN_LIKE_PATTERN.search(text)
        or len(text) > _ERROR_MAX_LEN
    ):
        first_line = text.splitlines()[0][:200]
        if _SECRET_PATTERN.search(first_line) or _TOKEN_LIKE_PATTERN.search(first_line):
            return "Delivery failed. Check provider configuration."
        if len(text) > _ERROR_MAX_LEN:
            return first_line[:200] + "…"
        return first_line
    if "\n" in text:
        return text.splitlines()[0][:200]
    return text


class NotificationResponse(BaseModel):
    id: UUID
    channel: str
    recipient: str
    subject: Optional[str] = None
    body_preview: Optional[str] = None
    body: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    sent_at: Optional[datetime] = None
    created_at: datetime
    shipment_id: Optional[UUID] = None
    tracking_number: Optional[str] = None

    class Config:
        from_attributes = True


class NotificationListResponse(BaseModel):
    items: List[NotificationResponse]
    total: int = Field(ge=0)
    skip: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)


class NotificationStatsResponse(BaseModel):
    total: int = Field(ge=0)
    failed: int = Field(ge=0)
    sent: int = Field(ge=0)
    mock_sent: int = Field(ge=0)


class NotificationRetryResponse(BaseModel):
    ok: bool = True
    notification: NotificationResponse

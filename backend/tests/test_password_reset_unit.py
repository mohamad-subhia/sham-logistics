"""Password reset service unit tests (mocked)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.password_reset_service import PasswordResetService


@pytest.mark.asyncio
async def test_request_reset_unknown_email_returns_none():
    db = MagicMock()
    db.scalars = AsyncMock(return_value=MagicMock(all=lambda: []))
    svc = PasswordResetService(db)
    with patch("app.services.password_reset_service.send_email", new_callable=AsyncMock):
        assert await svc.request_reset("nobody@example.com") is None

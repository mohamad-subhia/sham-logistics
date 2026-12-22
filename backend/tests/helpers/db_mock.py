"""Test doubles for SQLAlchemy AsyncSession — sync add(), async flush/commit."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock


def make_async_db_mock() -> AsyncMock:
    """
    Build an AsyncSession mock that mirrors real SQLAlchemy behavior:

    ``add()`` is synchronous; ``flush()``, ``commit()``, and ``refresh()`` are awaitable.
    Using a plain ``AsyncMock()`` for the session makes ``add`` async and triggers
    ``RuntimeWarning: coroutine was never awaited`` in audit/notify code paths.
    """
    db = AsyncMock()
    db.add = MagicMock()
    return db

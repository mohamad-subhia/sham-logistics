"""List and revoke user sessions."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_session import UserSession


def parse_user_agent(ua: Optional[str]) -> tuple[str, str]:
    """Return (device_label, browser_label)."""
    if not ua:
        return "Unknown device", "Unknown browser"
    ua_l = ua.lower()
    browser = "Browser"
    if "edg/" in ua_l or "edge" in ua_l:
        browser = "Edge"
    elif "chrome" in ua_l and "chromium" not in ua_l:
        browser = "Chrome"
    elif "firefox" in ua_l:
        browser = "Firefox"
    elif "safari" in ua_l and "chrome" not in ua_l:
        browser = "Safari"

    device = "Desktop"
    if "mobile" in ua_l or "iphone" in ua_l or "android" in ua_l:
        device = "Mobile"
    elif "ipad" in ua_l or "tablet" in ua_l:
        device = "Tablet"
    return device, browser


class SessionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_active_sessions(
        self,
        user_id: UUID,
        *,
        current_session_id: Optional[UUID] = None,
    ) -> list[UserSession]:
        now = datetime.now(timezone.utc)
        rows = (
            await self.db.scalars(
                select(UserSession)
                .where(
                    UserSession.user_id == user_id,
                    UserSession.revoked_at.is_(None),
                    UserSession.expires_at > now,
                )
                .order_by(UserSession.last_seen_at.desc().nullslast(), UserSession.created_at.desc())
            )
        ).all()
        return list(rows)

    async def touch_session(self, session_id: UUID) -> None:
        sess = await self.db.get(UserSession, session_id)
        if sess and not sess.revoked_at:
            sess.last_seen_at = datetime.now(timezone.utc)

    async def revoke_session(self, user_id: UUID, session_id: UUID) -> bool:
        sess = await self.db.get(UserSession, session_id)
        if not sess or sess.user_id != user_id or sess.revoked_at:
            return False
        sess.revoked_at = datetime.now(timezone.utc)
        return True

    async def revoke_all_except(
        self,
        user_id: UUID,
        *,
        keep_session_id: Optional[UUID] = None,
    ) -> int:
        now = datetime.now(timezone.utc)
        rows = (
            await self.db.scalars(
                select(UserSession).where(
                    UserSession.user_id == user_id,
                    UserSession.revoked_at.is_(None),
                )
            )
        ).all()
        count = 0
        for s in rows:
            if keep_session_id and s.id == keep_session_id:
                continue
            s.revoked_at = now
            count += 1
        return count

    async def revoke_all(self, user_id: UUID) -> int:
        return await self.revoke_all_except(user_id, keep_session_id=None)

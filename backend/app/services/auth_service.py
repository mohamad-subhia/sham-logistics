"""Auth service with refresh rotation, jti, and session ids."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from uuid import UUID, uuid4

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
    verify_token,
)
from app.models.user import User
from app.models.user_session import UserSession


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def issue_tokens(
        self,
        user: User,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        revoke_existing: bool = False,
    ) -> Tuple[str, str]:
        """Create access + refresh JWT and persist refresh as HMAC hash only."""
        if revoke_existing:
            await self.revoke_all_sessions(user.id)

        now = datetime.now(timezone.utc)
        session_id = uuid4()
        jti = str(uuid4())
        exp = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        refresh = create_refresh_token(
            data={"sub": str(user.id), "sid": str(session_id), "jti": jti}
        )
        access = create_access_token(
            data={"sub": str(user.id), "sid": str(session_id)}
        )

        sess = UserSession(
            id=session_id,
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=hash_refresh_token(refresh),
            token_jti=jti,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=exp,
            last_seen_at=now,
        )
        self.db.add(sess)

        user.refresh_token = None
        user.refresh_token_expires_at = None

        await self.db.flush()
        return access, refresh

    async def rotate_refresh(
        self,
        refresh_token_plain: str,
    ) -> Optional[Tuple[User, str, str]]:
        """Validate refresh JWT + stored hash; rotate to new pair."""
        payload = verify_token(refresh_token_plain, token_type="refresh")
        if not payload or not payload.get("sub"):
            return None

        user_id = UUID(payload["sub"])
        now = datetime.now(timezone.utc)
        th = hash_refresh_token(refresh_token_plain)
        jti = payload.get("jti")
        sid_raw = payload.get("sid")

        query = select(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.token_hash == th,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        if jti:
            query = query.where(UserSession.token_jti == jti)

        result = await self.db.execute(query)
        sess = result.scalar_one_or_none()
        user = await self.db.get(User, user_id)
        if not user or not user.is_active:
            return None

        if sess:
            sess.revoked_at = now
            access, refresh = await self.issue_tokens(
                user,
                ip_address=sess.ip_address,
                user_agent=sess.user_agent,
                revoke_existing=False,
            )
            return user, access, refresh

        if user.refresh_token == refresh_token_plain:
            user.refresh_token = None
            user.refresh_token_expires_at = None
            access, refresh = await self.issue_tokens(user)
            return user, access, refresh

        return None

    async def revoke_all_sessions(self, user_id: UUID) -> None:
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(UserSession).where(
                and_(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            )
        )
        for s in result.scalars().all():
            s.revoked_at = now

    async def revoke_session_by_refresh(self, refresh_token_plain: str) -> bool:
        payload = verify_token(refresh_token_plain, token_type="refresh")
        if not payload or not payload.get("sub"):
            return False
        user_id = UUID(payload["sub"])
        th = hash_refresh_token(refresh_token_plain)
        jti = payload.get("jti")
        query = select(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.token_hash == th,
            UserSession.revoked_at.is_(None),
        )
        if jti:
            query = query.where(UserSession.token_jti == jti)
        result = await self.db.execute(query)
        sess = result.scalar_one_or_none()
        if not sess:
            return False
        sess.revoked_at = datetime.now(timezone.utc)
        return True

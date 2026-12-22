"""Self-service password reset (forgot / reset)."""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import get_password_hash, hash_refresh_token
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.email_dispatch import send_email

logger = logging.getLogger(__name__)

RESET_MINUTES = 30


def _hash_reset_token(token: str) -> str:
    return hash_refresh_token(token)


def build_reset_email(
    user_name: str,
    reset_url: str,
    *,
    language: str = "en",
) -> tuple[str, str, str]:
    if language == "ar":
        subject = "إعادة تعيين كلمة المرور | Sham Logistics"
        text = (
            f"مرحباً {user_name},\n\n"
            f"الرابط: {reset_url}\n\n"
            f"ينتهي خلال {RESET_MINUTES} دقيقة.\n"
        )
        html = (
            f"<p>مرحباً {user_name},</p>"
            f"<p>اضغط <a href=\"{reset_url}\">هنا</a> لإعادة تعيين كلمة المرور.</p>"
            f"<p>ينتهي الرابط خلال {RESET_MINUTES} دقيقة.</p>"
        )
    else:
        subject = "Reset your password | Sham Logistics"
        text = (
            f"Hello {user_name},\n\n"
            f"We received a password reset request.\n"
            f"Link: {reset_url}\n\n"
            f"This link expires in {RESET_MINUTES} minutes.\n"
            f"If you did not request this, ignore this email.\n"
        )
        html = (
            f"<p>Hello {user_name},</p>"
            f"<p><a href=\"{reset_url}\">Reset your password</a></p>"
            f"<p>Expires in {RESET_MINUTES} minutes.</p>"
        )
    return subject, text, html


async def _pick_reset_user(db: AsyncSession, email: str) -> Optional[User]:
    em = email.strip().lower()
    rows = (
        await db.scalars(
            select(User).where(
                func.lower(User.email) == em,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
    ).all()
    if not rows:
        return None
    # Prefer tenant staff over portal-only accounts when email is shared.
    staff = [u for u in rows if u.tenant_id is not None]
    if staff:
        staff.sort(key=lambda u: str(u.id))
        return staff[0]
    rows.sort(key=lambda u: str(u.id))
    return rows[0]


class PasswordResetService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def request_reset(self, email: str) -> Optional[str]:
        """Create token and send email. Returns plain token in dev mock mode only."""
        user = await _pick_reset_user(self.db, email)
        if not user:
            return None

        now = datetime.now(timezone.utc)
        # Invalidate previous unused tokens
        existing = (
            await self.db.scalars(
                select(PasswordResetToken).where(
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.used_at.is_(None),
                    PasswordResetToken.expires_at > now,
                )
            )
        ).all()
        for row in existing:
            row.used_at = now

        plain = secrets.token_urlsafe(32)
        token_row = PasswordResetToken(
            user_id=user.id,
            token_hash=_hash_reset_token(plain),
            expires_at=now + timedelta(minutes=RESET_MINUTES),
        )
        self.db.add(token_row)
        await self.db.flush()

        base = settings.PUBLIC_FRONTEND_URL.rstrip("/")
        reset_url = f"{base}/reset-password?token={plain}"
        subj, text, html = build_reset_email(user.full_name or user.email, reset_url)
        try:
            await send_email(user.email, subj, text, html_body=html)
        except Exception as exc:
            logger.warning("Reset email failed for %s: %s", user.email, exc)

        if settings.ENVIRONMENT == "development" and not settings.EMAIL_ENABLED:
            return plain
        return None

    async def reset_password(self, token_plain: str, new_password: str) -> bool:
        now = datetime.now(timezone.utc)
        th = _hash_reset_token(token_plain)
        row = await self.db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == th,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
        )
        if not row:
            return False

        user = await self.db.get(User, row.user_id)
        if not user or not user.is_active or user.deleted_at:
            return False

        row.used_at = now
        user.hashed_password = get_password_hash(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None

        await AuthService(self.db).revoke_all_sessions(user.id)
        user.refresh_token = None
        user.refresh_token_expires_at = None
        await self.db.flush()
        return True

    async def count_recent_requests(self, email: str, *, within_minutes: int = 60) -> int:
        em = email.strip().lower()
        since = datetime.now(timezone.utc) - timedelta(minutes=within_minutes)
        user = await _pick_reset_user(self.db, email)
        if not user:
            return 0
        count = await self.db.scalar(
            select(func.count())
            .select_from(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.created_at >= since,
            )
        )
        return int(count or 0)

"""Linked OAuth provider identities for users."""

from __future__ import annotations

import enum

from sqlalchemy import Column, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID

from app.models.base import BaseModel


class OAuthProvider(str, enum.Enum):
    GOOGLE = "google"
    MICROSOFT = "microsoft"
    FACEBOOK = "facebook"
    X = "x"


class UserSocialAccount(BaseModel):
    __tablename__ = "user_social_accounts"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider = Column(String(32), nullable=False, index=True)
    provider_subject = Column(String(255), nullable=False)
    provider_email = Column(String(255), nullable=True)

    __table_args__ = (
        UniqueConstraint("provider", "provider_subject", name="uq_social_provider_subject"),
    )

    def __repr__(self) -> str:
        return f"<UserSocialAccount provider={self.provider} user_id={self.user_id}>"

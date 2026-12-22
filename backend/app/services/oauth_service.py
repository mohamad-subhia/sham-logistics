"""OAuth 2.0 / OIDC helpers for Google and Microsoft social login."""

from __future__ import annotations

import base64
import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from urllib.parse import urlencode
from uuid import UUID, uuid4

import httpx
from jose import jwt
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, get_password_hash
from app.models.user import User, UserRole
from app.models.user_social_account import OAuthProvider, UserSocialAccount
from app.services.customer_portal_links import link_matching_tenant_customers_for_portal

logger = logging.getLogger(__name__)

OAuthIntent = Literal["login", "customer", "company"]

IMPLEMENTED_PROVIDERS: frozenset[str] = frozenset(
    {OAuthProvider.GOOGLE.value, OAuthProvider.MICROSOFT.value}
)
ALL_PROVIDERS: frozenset[str] = frozenset(p.value for p in OAuthProvider)

_STAFF_EMAIL_BLOCKS_PORTAL_REGISTRATION = frozenset(
    {
        UserRole.SUPER_ADMIN,
        UserRole.ADMIN,
        UserRole.LOGISTICS_MANAGER,
        UserRole.DRIVER,
        UserRole.MANUFACTURER,
    }
)

# Fallback single-use ticket store when Redis is unavailable (dev/tests).
_memory_used_exchange_jtis: set[str] = set()


class OAuthError(Exception):
    """Safe, user-facing OAuth failure (no provider token details)."""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class ProviderProfile:
    subject: str
    email: str
    email_verified: bool
    full_name: str


@dataclass(frozen=True)
class ProviderConfig:
    provider: str
    client_id: str
    client_secret: str
    redirect_uri: str
    authorize_url: str
    token_url: str
    scopes: tuple[str, ...]
    use_pkce: bool = True


def _oauth_callback_url(provider: str) -> str:
    explicit = {
        OAuthProvider.GOOGLE.value: settings.GOOGLE_REDIRECT_URI,
        OAuthProvider.MICROSOFT.value: settings.MICROSOFT_REDIRECT_URI,
    }.get(provider, "").strip()
    if explicit:
        return explicit
    return f"http://localhost:8000/api/v1/auth/oauth/{provider}/callback"


def provider_config(provider: str) -> Optional[ProviderConfig]:
    p = provider.lower()
    if p == OAuthProvider.GOOGLE.value:
        cid = settings.GOOGLE_CLIENT_ID.strip()
        secret = settings.GOOGLE_CLIENT_SECRET.strip()
        redirect = _oauth_callback_url(p)
        if not cid or not secret or not redirect:
            return None
        return ProviderConfig(
            provider=p,
            client_id=cid,
            client_secret=secret,
            redirect_uri=redirect,
            authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
            token_url="https://oauth2.googleapis.com/token",
            scopes=("openid", "email", "profile"),
        )
    if p == OAuthProvider.MICROSOFT.value:
        cid = settings.MICROSOFT_CLIENT_ID.strip()
        secret = settings.MICROSOFT_CLIENT_SECRET.strip()
        redirect = _oauth_callback_url(p)
        if not cid or not secret or not redirect:
            return None
        return ProviderConfig(
            provider=p,
            client_id=cid,
            client_secret=secret,
            redirect_uri=redirect,
            authorize_url="https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
            token_url="https://login.microsoftonline.com/common/oauth2/v2.0/token",
            scopes=("openid", "email", "profile", "User.Read"),
        )
    return None


def is_provider_implemented(provider: str) -> bool:
    return provider.lower() in IMPLEMENTED_PROVIDERS


def is_provider_configured(provider: str) -> bool:
    return provider_config(provider) is not None


def list_public_providers() -> list[dict]:
    rows = []
    for p in OAuthProvider:
        pid = p.value
        implemented = pid in IMPLEMENTED_PROVIDERS
        enabled = implemented and is_provider_configured(pid)
        rows.append(
            {
                "id": pid,
                "implemented": implemented,
                "enabled": enabled,
            }
        )
    return rows


def _pkce_verifier() -> str:
    return secrets.token_urlsafe(64)[:128]


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def create_oauth_state_token(
    *,
    provider: str,
    intent: OAuthIntent,
    code_verifier: str,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "type": "oauth_state",
        "provider": provider,
        "intent": intent,
        "cv": code_verifier,
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=settings.OAUTH_STATE_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_oauth_state_token(state: str) -> Optional[dict]:
    try:
        payload = jwt.decode(
            state,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except Exception:
        return None
    if payload.get("type") != "oauth_state":
        return None
    if payload.get("provider") not in ALL_PROVIDERS:
        return None
    if payload.get("intent") not in ("login", "customer", "company"):
        return None
    if not payload.get("cv"):
        return None
    return payload


def build_authorization_url(cfg: ProviderConfig, *, state: str, code_verifier: str) -> str:
    params = {
        "client_id": cfg.client_id,
        "redirect_uri": cfg.redirect_uri,
        "response_type": "code",
        "scope": " ".join(cfg.scopes),
        "state": state,
    }
    if cfg.use_pkce:
        params["code_challenge"] = _pkce_challenge(code_verifier)
        params["code_challenge_method"] = "S256"
    if cfg.provider == OAuthProvider.GOOGLE.value:
        params["access_type"] = "online"
        params["prompt"] = "select_account"
    return f"{cfg.authorize_url}?{urlencode(params)}"


async def _exchange_authorization_code(
    cfg: ProviderConfig,
    *,
    code: str,
    code_verifier: str,
) -> dict:
    data = {
        "client_id": cfg.client_id,
        "client_secret": cfg.client_secret,
        "code": code,
        "redirect_uri": cfg.redirect_uri,
        "grant_type": "authorization_code",
    }
    if cfg.use_pkce:
        data["code_verifier"] = code_verifier
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(cfg.token_url, data=data)
    if resp.status_code >= 400:
        logger.warning("OAuth token exchange failed for %s (%s)", cfg.provider, resp.status_code)
        raise OAuthError("token_exchange_failed", "Could not complete sign-in with provider.")
    return resp.json()


async def _fetch_google_profile(access_token: str) -> ProviderProfile:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if resp.status_code >= 400:
        raise OAuthError("profile_fetch_failed", "Could not read profile from Google.")
    data = resp.json()
    email = (data.get("email") or "").strip().lower()
    return ProviderProfile(
        subject=str(data.get("sub") or ""),
        email=email,
        email_verified=bool(data.get("email_verified")),
        full_name=(data.get("name") or email.split("@")[0] or "User").strip(),
    )


async def _fetch_microsoft_profile(access_token: str, id_token: Optional[str]) -> ProviderProfile:
    email = ""
    email_verified = False
    subject = ""
    full_name = "User"

    if id_token:
        try:
            claims = jwt.get_unverified_claims(id_token)
            subject = str(claims.get("sub") or claims.get("oid") or "")
            email = (claims.get("email") or claims.get("preferred_username") or "").strip().lower()
            email_verified = bool(claims.get("email_verified", True))
            full_name = (claims.get("name") or full_name).strip()
        except Exception:
            pass

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            "https://graph.microsoft.com/v1.0/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if resp.status_code < 400:
        data = resp.json()
        subject = subject or str(data.get("id") or "")
        email = email or (data.get("mail") or data.get("userPrincipalName") or "").strip().lower()
        full_name = (data.get("displayName") or full_name).strip()
        if email:
            email_verified = True

    if not subject or not email:
        raise OAuthError("profile_fetch_failed", "Could not read profile from Microsoft.")

    return ProviderProfile(
        subject=subject,
        email=email,
        email_verified=email_verified,
        full_name=full_name or email.split("@")[0] or "User",
    )


async def fetch_provider_profile(
    cfg: ProviderConfig,
    token_payload: dict,
) -> ProviderProfile:
    access_token = token_payload.get("access_token")
    if not access_token:
        raise OAuthError("token_exchange_failed", "Provider did not return an access token.")
    if cfg.provider == OAuthProvider.GOOGLE.value:
        return await _fetch_google_profile(access_token)
    if cfg.provider == OAuthProvider.MICROSOFT.value:
        return await _fetch_microsoft_profile(access_token, token_payload.get("id_token"))
    raise OAuthError("unsupported_provider", "This sign-in provider is not available.")


async def _users_by_normalized_email(db: AsyncSession, email: str) -> list[User]:
    em = email.strip().lower()
    r = await db.execute(select(User).where(func.lower(User.email) == em))
    return list(r.scalars().all())


async def _find_social_account(
    db: AsyncSession,
    *,
    provider: str,
    subject: str,
) -> Optional[UserSocialAccount]:
    r = await db.execute(
        select(UserSocialAccount).where(
            UserSocialAccount.provider == provider,
            UserSocialAccount.provider_subject == subject,
        )
    )
    return r.scalar_one_or_none()


def _assert_user_can_login(user: User) -> None:
    now = datetime.now(timezone.utc)
    if user.deleted_at:
        raise OAuthError("account_disabled", "Account is not available.")
    if not user.is_active:
        raise OAuthError("account_disabled", "User account is inactive.")
    if user.locked_until and user.locked_until > now:
        raise OAuthError("account_locked", "Account temporarily locked. Try again later.")


def _pick_user_for_login(users: list[User]) -> Optional[User]:
    if not users:
        return None
    portals = [u for u in users if u.tenant_id is None and u.role == UserRole.CUSTOMER]
    if portals:
        portals.sort(key=lambda u: str(u.id))
        return portals[0]
    verified = [u for u in users if u.is_verified]
    if verified:
        verified.sort(key=lambda u: str(u.id))
        return verified[0]
    return None


def _pick_verified_user_for_link(users: list[User]) -> Optional[User]:
    verified = [u for u in users if u.is_verified]
    if not verified:
        return None
    verified.sort(key=lambda u: str(u.id))
    return verified[0]


async def _link_social_account(
    db: AsyncSession,
    *,
    user: User,
    provider: str,
    profile: ProviderProfile,
) -> UserSocialAccount:
    existing = await _find_social_account(
        db, provider=provider, subject=profile.subject
    )
    if existing:
        if existing.user_id != user.id:
            raise OAuthError("account_conflict", "This social account is linked to another user.")
        return existing
    row = UserSocialAccount(
        user_id=user.id,
        provider=provider,
        provider_subject=profile.subject,
        provider_email=profile.email,
    )
    db.add(row)
    await db.flush()
    return row


def _oauth_only_password_hash() -> str:
    return get_password_hash(secrets.token_urlsafe(48))


async def _create_portal_customer(
    db: AsyncSession,
    profile: ProviderProfile,
) -> User:
    existing = await _users_by_normalized_email(db, profile.email)
    if any(u.tenant_id is None for u in existing):
        raise OAuthError("account_exists", "Portal recipient account already exists for this email.")
    if any(u.role in _STAFF_EMAIL_BLOCKS_PORTAL_REGISTRATION for u in existing):
        raise OAuthError("account_conflict", "This email is already used by a logistics team account.")

    user = User(
        id=uuid4(),
        email=profile.email,
        hashed_password=_oauth_only_password_hash(),
        full_name=profile.full_name[:255],
        role=UserRole.CUSTOMER,
        tenant_id=None,
        is_active=True,
        is_verified=True,
        last_login=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()
    await link_matching_tenant_customers_for_portal(db, user)
    return user


async def resolve_oauth_user(
    db: AsyncSession,
    *,
    provider: str,
    intent: OAuthIntent,
    profile: ProviderProfile,
) -> User:
    if not profile.subject:
        raise OAuthError("profile_invalid", "Provider profile is incomplete.")
    if not profile.email:
        raise OAuthError("email_required", "Provider did not share an email address.")
    if not profile.email_verified:
        raise OAuthError("email_not_verified", "Provider email is not verified.")

    linked = await _find_social_account(db, provider=provider, subject=profile.subject)
    if linked:
        user = await db.get(User, linked.user_id)
        if not user:
            raise OAuthError("account_not_found", "Linked account no longer exists.")
        _assert_user_can_login(user)
        return user

    same_email = await _users_by_normalized_email(db, profile.email)

    if intent == "customer":
        portal_existing = [u for u in same_email if u.tenant_id is None]
        if portal_existing:
            user = portal_existing[0]
            _assert_user_can_login(user)
            await _link_social_account(db, user=user, provider=provider, profile=profile)
            return user
        if same_email:
            verified = _pick_verified_user_for_link(same_email)
            if verified:
                _assert_user_can_login(verified)
                await _link_social_account(db, user=verified, provider=provider, profile=profile)
                return verified
            raise OAuthError(
                "email_not_verified",
                "An account exists for this email but is not verified. Use email sign-in.",
            )
        user = await _create_portal_customer(db, profile)
        await _link_social_account(db, user=user, provider=provider, profile=profile)
        return user

    if intent == "company":
        if not same_email:
            raise OAuthError(
                "company_registration_required",
                "No company workspace found for this email. Register your company first.",
            )
        admin_users = [
            u
            for u in same_email
            if u.role in (UserRole.ADMIN, UserRole.ORG_ADMIN) and u.tenant_id is not None
        ]
        if not admin_users:
            raise OAuthError(
                "company_registration_required",
                "No company workspace found for this email. Register your company first.",
            )
        user = admin_users[0]
        _assert_user_can_login(user)
        await _link_social_account(db, user=user, provider=provider, profile=profile)
        return user

    # intent == login
    if same_email:
        verified = _pick_verified_user_for_link(same_email)
        if verified:
            _assert_user_can_login(verified)
            await _link_social_account(db, user=verified, provider=provider, profile=profile)
            return verified
        raise OAuthError(
            "email_not_verified",
            "An account exists for this email but is not verified. Use email sign-in.",
        )

    raise OAuthError(
        "account_not_found",
        "No account found for this email. Create an account first.",
    )


def create_exchange_ticket(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "type": "oauth_exchange",
        "sub": str(user_id),
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(seconds=settings.OAUTH_EXCHANGE_EXPIRE_SECONDS),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_exchange_ticket(ticket: str) -> Optional[tuple[UUID, str]]:
    """Return (user_id, jti) when ticket JWT is valid."""
    try:
        payload = jwt.decode(
            ticket,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except Exception:
        return None
    if payload.get("type") != "oauth_exchange":
        return None
    jti = payload.get("jti")
    sub = payload.get("sub")
    if not jti or not sub:
        return None
    try:
        return UUID(sub), str(jti)
    except ValueError:
        return None


async def consume_exchange_ticket(ticket: str) -> Optional[UUID]:
    """Validate one-time exchange ticket and mark it used."""
    decoded = decode_exchange_ticket(ticket)
    if not decoded:
        return None
    user_id, jti = decoded
    if jti in _memory_used_exchange_jtis:
        return None
    key = f"oauth:exchange:{jti}"
    try:
        from app.core.redis import RedisManager

        redis = await RedisManager.get_instance()
        ok = await redis.set(key, "1", nx=True, ex=120)
        if not ok:
            _memory_used_exchange_jtis.add(jti)
            return None
    except Exception:
        pass
    _memory_used_exchange_jtis.add(jti)
    return user_id

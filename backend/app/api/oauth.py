"""OAuth social login routes (Google, Microsoft)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Literal, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    OAuthExchangeRequest,
    OAuthProviderInfo,
    OAuthProvidersResponse,
    OAuthStartResponse,
    TokenResponse,
    UserTokenInfo,
)
from app.services.auth_service import AuthService
from app.services.oauth_service import (
    OAuthError,
    OAuthIntent,
    ALL_PROVIDERS,
    build_authorization_url,
    consume_exchange_ticket,
    create_exchange_ticket,
    create_oauth_state_token,
    fetch_provider_profile,
    is_provider_implemented,
    list_public_providers,
    provider_config,
    resolve_oauth_user,
    verify_oauth_state_token,
    _exchange_authorization_code,
    _pkce_verifier,
)
from app.audit.events import AuditEntityType, AuditEvent
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import AuditContext

logger = logging.getLogger(__name__)

router = APIRouter(tags=["OAuth"])


def _frontend_oauth_callback_url(**params: str) -> str:
    base = settings.PUBLIC_FRONTEND_URL.rstrip("/")
    q = urlencode({k: v for k, v in params.items() if v})
    return f"{base}/auth/oauth/callback?{q}" if q else f"{base}/auth/oauth/callback"


def _normalize_intent(intent: Optional[str]) -> OAuthIntent:
    if intent in ("login", "customer", "company"):
        return intent  # type: ignore[return-value]
    return "login"


def _normalize_provider(provider: str) -> str:
    return provider.strip().lower()


@router.get("/oauth/providers", response_model=OAuthProvidersResponse)
async def oauth_providers():
    return OAuthProvidersResponse(
        providers=[OAuthProviderInfo(**row) for row in list_public_providers()]
    )


@router.get("/oauth/{provider}/start")
async def oauth_start(
    provider: str,
    request: Request,
    intent: Literal["login", "customer", "company"] = Query("login"),
    redirect: bool = Query(True, description="When false, return JSON authorization_url"),
):
    pid = _normalize_provider(provider)
    if pid not in ALL_PROVIDERS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown provider")
    if not is_provider_implemented(pid):
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Provider is not implemented yet",
        )
    cfg = provider_config(pid)
    if not cfg:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Provider is not configured",
        )

    code_verifier = _pkce_verifier()
    state = create_oauth_state_token(
        provider=pid,
        intent=_normalize_intent(intent),
        code_verifier=code_verifier,
    )
    authorization_url = build_authorization_url(cfg, state=state, code_verifier=code_verifier)

    if not redirect:
        return OAuthStartResponse(authorization_url=authorization_url)

    return RedirectResponse(url=authorization_url, status_code=status.HTTP_302_FOUND)


@router.get("/oauth/{provider}/callback")
async def oauth_callback(
    provider: str,
    request: Request,
    code: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    error: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    pid = _normalize_provider(provider)
    if error:
        return RedirectResponse(
            url=_frontend_oauth_callback_url(error="provider_cancelled"),
            status_code=status.HTTP_302_FOUND,
        )
    if not code or not state:
        return RedirectResponse(
            url=_frontend_oauth_callback_url(error="invalid_callback"),
            status_code=status.HTTP_302_FOUND,
        )
    if pid not in ALL_PROVIDERS or not is_provider_implemented(pid):
        return RedirectResponse(
            url=_frontend_oauth_callback_url(error="unsupported_provider"),
            status_code=status.HTTP_302_FOUND,
        )

    state_payload = verify_oauth_state_token(state)
    if not state_payload or state_payload.get("provider") != pid:
        return RedirectResponse(
            url=_frontend_oauth_callback_url(error="invalid_state"),
            status_code=status.HTTP_302_FOUND,
        )

    cfg = provider_config(pid)
    if not cfg:
        return RedirectResponse(
            url=_frontend_oauth_callback_url(error="provider_unavailable"),
            status_code=status.HTTP_302_FOUND,
        )

    client_host = request.client.host if request.client else None
    ua = (request.headers.get("user-agent") or "")[:2000]

    try:
        token_payload = await _exchange_authorization_code(
            cfg,
            code=code,
            code_verifier=str(state_payload["cv"]),
        )
        profile = await fetch_provider_profile(cfg, token_payload)
        user = await resolve_oauth_user(
            db,
            provider=pid,
            intent=state_payload["intent"],
            profile=profile,
        )
        user.last_login = datetime.now(timezone.utc)
        db.add(user)

        ticket = create_exchange_ticket(user.id)
        oauth_ctx = AuditContext(
            actor_user_id=user.id,
            actor_role=user.role.value,
            ip_address=client_host,
            user_agent=ua,
        )
        await AuditLoggerService(db).log_security_event(
            AuditEvent.OAUTH_LOGIN_SUCCESS,
            entity_type=AuditEntityType.USER,
            entity_id=user.id,
            tenant_id=user.tenant_id,
            new_values={"provider": pid, "intent": state_payload["intent"]},
            audit_ctx=oauth_ctx,
        )
        await db.commit()

        return RedirectResponse(
            url=_frontend_oauth_callback_url(ticket=ticket),
            status_code=status.HTTP_302_FOUND,
        )
    except OAuthError as exc:
        fail_ctx = AuditContext(ip_address=client_host, user_agent=ua)
        await AuditLoggerService(db).log_security_event(
            AuditEvent.OAUTH_LOGIN_FAILED,
            entity_type=AuditEntityType.OAUTH,
            new_values={"provider": pid, "code": exc.code},
            audit_ctx=fail_ctx,
        )
        await db.commit()
        return RedirectResponse(
            url=_frontend_oauth_callback_url(error=exc.code),
            status_code=status.HTTP_302_FOUND,
        )
    except Exception:
        logger.exception("OAuth callback failed for provider %s", pid)
        await db.rollback()
        return RedirectResponse(
            url=_frontend_oauth_callback_url(error="oauth_failed"),
            status_code=status.HTTP_302_FOUND,
        )


@router.post("/oauth/exchange", response_model=TokenResponse)
async def oauth_exchange(
    body: OAuthExchangeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user_id = await consume_exchange_ticket(body.ticket)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired sign-in ticket",
        )

    user = await db.get(User, user_id)
    if not user or not user.is_active or user.deleted_at:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not available",
        )

    client_host = request.client.host if request.client else None
    ua = (request.headers.get("user-agent") or "")[:2000]
    auth_svc = AuthService(db)
    access_token, refresh_token = await auth_svc.issue_tokens(
        user,
        ip_address=client_host,
        user_agent=ua,
        revoke_existing=False,
    )
    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserTokenInfo(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            tenant_id=user.tenant_id,
            role=user.role.value,
        ),
    )

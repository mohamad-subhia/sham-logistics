"""Authenticated geocoding (Mapbox server-side)."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.core.cache_service import cache_service
from app.core.config import settings
from app.core.redis import RedisManager
from app.models.user import User
from app.schemas.geocoding import GeocodeResolveRequest, GeocodeResolveResponse
from app.services.geocoding_service import (
    MAX_QUERY_LEN,
    build_search_text,
    normalize_search_text,
    resolve_with_mapbox,
)
from app.ai.services.cost_policy import tenant_cost_policy

logger = logging.getLogger(__name__)

router = APIRouter()

_DEBOUNCE_WINDOW_SECONDS = 1


def _cache_key_for_query(tenant_key: str, text: str) -> str:
    return cache_service.tenant_key(tenant_key, "geocoding", "resolve", normalize_search_text(text))


def _stale_key(cache_key: str) -> str:
    return f"{cache_key}:stale"


@router.post("/resolve", response_model=GeocodeResolveResponse)
async def resolve_location(
    body: GeocodeResolveRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Resolve structured address fields to coordinates using Mapbox (server-side token).

    Requires at least **address** or **city**. Optional **country** narrows results.
    """
    _ = current_user  # auth only

    a = (body.address or "").strip() or None
    c = (body.city or "").strip() or None
    co = (body.country or "").strip() or None

    if not a and not c:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Address or city is required.",
        )

    text = build_search_text(a, c, co)
    if len(text) > MAX_QUERY_LEN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search text is too long.",
        )

    if not (settings.MAPBOX_TOKEN or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Geocoding is not configured.",
        )
    tenant_key = str(getattr(current_user, "tenant_id", None) or getattr(current_user, "id", None) or "global")
    query_cache_key = _cache_key_for_query(tenant_key, text)
    frequency = 1
    cached = await cache_service.get(query_cache_key)
    if cached:
        return GeocodeResolveResponse.model_validate(cached)
    stale = await cache_service.get(_stale_key(query_cache_key))
    if stale:
        return GeocodeResolveResponse.model_validate(stale)
    if settings.EXTERNAL_SIGNALS_COST_SAVER_MODE:
        strategy = await tenant_cost_policy.evaluate_cost_strategy(tenant_key)
        if str(strategy.get("action")) in {"heuristic_only", "block"}:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Geocoding temporarily in fallback mode due to cost limits.",
            )
        if not await tenant_cost_policy.global_external_calls_allowed():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="External geocoding disabled by global budget circuit breaker.",
            )
        try:
            redis = await RedisManager.get_instance()
            freq_key = cache_service.tenant_key(tenant_key, "geocoding", "frequency", normalize_search_text(text))
            frequency = int(await redis.incr(freq_key))
            await redis.expire(freq_key, 86400 * 2)
            debounce_key = cache_service.tenant_key(
                tenant_key, "geocoding", "debounce", str(int(datetime.now(timezone.utc).timestamp()))
            )
            accepted = await redis.set(debounce_key, "1", ex=_DEBOUNCE_WINDOW_SECONDS, nx=True)
            if not accepted:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many geocoding requests. Please retry shortly.",
                )
        except HTTPException:
            raise
        except Exception:
            logger.warning("Geocoding debounce guard unavailable; continuing without debounce.")

    try:
        result = await resolve_with_mapbox(address=a, city=c, country=co)
        payload = result.model_dump()
        adaptive_ttl = (
            600
            if frequency >= 50
            else 3600
            if frequency >= 10
            else settings.EXTERNAL_SIGNALS_GEOCODE_CACHE_TTL_SECONDS
        )
        await cache_service.set(
            query_cache_key,
            payload,
            ttl_seconds=adaptive_ttl,
        )
        await cache_service.set(
            _stale_key(query_cache_key),
            payload,
            ttl_seconds=settings.EXTERNAL_SIGNALS_STALE_FALLBACK_TTL_SECONDS,
        )
        await tenant_cost_policy.consume_external_cost(tenant_key, 0.002, api_type="geocoding")
        return result
    except ValueError as e:
        code = str(e) if e.args else ""
        if code == "QUERY_TOO_LONG" or code.endswith("QUERY_TOO_LONG"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Search text is too long.",
            ) from e
        if code == "ADDRESS_OR_CITY_REQUIRED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Address or city is required.",
            ) from e
        logger.exception("Unexpected geocoding validation error")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Geocoding provider failed.",
        ) from e
    except RuntimeError as e:
        msg = str(e)
        if msg == "NOT_CONFIGURED":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Geocoding is not configured.",
            ) from e
        if msg == "NOT_FOUND":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Location not found.",
            ) from e
        if msg == "PROVIDER_ERROR":
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Geocoding provider failed.",
            ) from e
        logger.exception("Geocoding runtime error: %s", msg)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Geocoding provider failed.",
        ) from e

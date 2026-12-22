"""Server-side geocoding via Mapbox (token from settings only)."""

from __future__ import annotations

import logging
import re
import unicodedata
from typing import Any, List
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.schemas.geocoding import GeocodeCandidate, GeocodeResolveResponse

logger = logging.getLogger(__name__)

# Path segment limit for Mapbox; full URL also has token params
MAX_QUERY_LEN = 400

MAPBOX_PLACES_URL = (
    "https://api.mapbox.com/geocoding/v5/mapbox.places/{query}.json"
)

_ABBREV_MAP = {
    "st": "street",
    "rd": "road",
    "ave": "avenue",
    "blvd": "boulevard",
    "sq": "square",
    "dr": "drive",
}


def normalize_search_text(text: str) -> str:
    value = unicodedata.normalize("NFKD", text or "")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.casefold()
    value = value.replace("،", ",")
    value = re.sub(r"[^\w\s,.-]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    parts = [part.strip() for part in value.split(",") if part.strip()]
    normalized_parts: list[str] = []
    for part in parts:
        tokens = part.split(" ")
        expanded = [_ABBREV_MAP.get(tok, tok) for tok in tokens]
        normalized_parts.append(" ".join(expanded))
    return ", ".join(normalized_parts)


def build_search_text(
    address: str | None, city: str | None, country: str | None
) -> str:
    parts: List[str] = []
    for raw in (address, city, country):
        if raw is None:
            continue
        s = str(raw).strip()
        if s:
            parts.append(s)
    return normalize_search_text(", ".join(parts))


def _must_have_address_or_city(address: str | None, city: str | None) -> None:
    a = (address or "").strip()
    c = (city or "").strip()
    if not a and not c:
        raise ValueError("ADDRESS_OR_CITY_REQUIRED")


def _features_to_candidates(features: List[dict[str, Any]]) -> List[GeocodeCandidate]:
    out: List[GeocodeCandidate] = []
    for f in features:
        center = f.get("center")
        if not center or not isinstance(center, list) or len(center) < 2:
            continue
        try:
            lng = float(center[0])
            lat = float(center[1])
        except (TypeError, ValueError):
            continue
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            continue
        name = f.get("place_name") or f.get("text") or ""
        if not isinstance(name, str):
            name = str(name)
        out.append(
            GeocodeCandidate(latitude=lat, longitude=lng, display_name=name.strip() or "—")
        )
    return out


async def resolve_with_mapbox(
    *,
    address: str | None,
    city: str | None,
    country: str | None,
) -> GeocodeResolveResponse:
    """
    Call Mapbox forward geocoding. Raises:
    - RuntimeError('NOT_CONFIGURED')
    - RuntimeError('NOT_FOUND')
    - RuntimeError('PROVIDER_ERROR')
    """
    _must_have_address_or_city(address, city)

    token = (settings.MAPBOX_TOKEN or "").strip()
    if not token:
        raise RuntimeError("NOT_CONFIGURED")

    q = build_search_text(address, city, country)
    if not q:
        raise RuntimeError("NOT_FOUND")
    if len(q) > MAX_QUERY_LEN:
        raise ValueError("QUERY_TOO_LONG")

    # Mapbox expects encoded path segment; keep reserved minimal
    encoded = quote(q, safe="")
    url = MAPBOX_PLACES_URL.format(query=encoded)
    params = {"access_token": token, "limit": 5}

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(12.0)) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as e:
        logger.warning("Mapbox geocoding HTTP error: %s %s", e.response.status_code, e)
        raise RuntimeError("PROVIDER_ERROR") from e
    except httpx.RequestError as e:
        logger.warning("Mapbox geocoding request failed: %s", e)
        raise RuntimeError("PROVIDER_ERROR") from e
    except ValueError as e:
        logger.warning("Mapbox geocoding invalid JSON: %s", e)
        raise RuntimeError("PROVIDER_ERROR") from e

    raw_features = data.get("features") if isinstance(data, dict) else None
    if not raw_features or not isinstance(raw_features, list):
        raise RuntimeError("NOT_FOUND")

    candidates = _features_to_candidates(raw_features)
    if not candidates:
        raise RuntimeError("NOT_FOUND")

    best = candidates[0]
    alts = candidates[1:] if len(candidates) > 1 else []

    return GeocodeResolveResponse(
        latitude=best.latitude,
        longitude=best.longitude,
        display_name=best.display_name,
        source="mapbox",
        alternatives=alts,
    )

"""Geocoding service and API behavior (Mapbox, no live HTTP in CI)."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.schemas.geocoding import GeocodeResolveRequest
from app.services.geocoding_service import (
    build_search_text,
    _features_to_candidates,
    resolve_with_mapbox,
)


def test_build_search_text_joins_parts():
    assert build_search_text("Main St", "Damascus", "Syria") == "main street, damascus, syria"


def test_build_search_text_skips_empty():
    assert build_search_text(None, "Damascus", None) == "damascus"


def test_features_to_candidates_reads_center_lng_lat():
    feats = [
        {"center": [36.2, 33.5], "place_name": "P1"},
        {"center": "bad"},
        {"center": [36.0, 33.0], "text": "P2"},
    ]
    out = _features_to_candidates(feats)
    assert len(out) == 2
    assert out[0].longitude == 36.2 and out[0].latitude == 33.5
    assert out[0].display_name == "P1"
    assert out[1].display_name == "P2"


@pytest.mark.asyncio
async def test_resolve_with_mapbox_maps_response(monkeypatch):
    monkeypatch.setattr(settings, "MAPBOX_TOKEN", "test-token")

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json = MagicMock(
        return_value={
            "features": [
                {
                    "center": [36.2765, 33.5138],
                    "place_name": "Main Street, Damascus, Syria",
                },
                {"center": [36.3, 33.6], "place_name": "Other"},
            ]
        }
    )

    mock_client = MagicMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.geocoding_service.httpx.AsyncClient",
        return_value=mock_client,
    ):
        out = await resolve_with_mapbox(
            address="Main Street", city="Damascus", country="Syria"
        )

    assert out.latitude == pytest.approx(33.5138)
    assert out.longitude == pytest.approx(36.2765)
    assert "Damascus" in out.display_name
    assert out.source == "mapbox"
    assert len(out.alternatives) == 1
    assert out.alternatives[0].latitude == pytest.approx(33.6)


@pytest.mark.asyncio
async def test_resolve_with_mapbox_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "MAPBOX_TOKEN", "")
    with pytest.raises(RuntimeError, match="NOT_CONFIGURED"):
        await resolve_with_mapbox(address="A", city=None, country=None)


@pytest.mark.asyncio
async def test_resolve_with_mapbox_not_found_empty_features(monkeypatch):
    monkeypatch.setattr(settings, "MAPBOX_TOKEN", "t")
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json = MagicMock(return_value={"features": []})
    mock_client = MagicMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    with patch(
        "app.services.geocoding_service.httpx.AsyncClient",
        return_value=mock_client,
    ):
        with pytest.raises(RuntimeError, match="NOT_FOUND"):
            await resolve_with_mapbox(address="Nowhere", city="Xyz", country=None)


@pytest.mark.asyncio
async def test_resolve_with_mapbox_provider_error_on_http(monkeypatch):
    monkeypatch.setattr(settings, "MAPBOX_TOKEN", "t")

    mock_response = MagicMock()
    mock_response.status_code = 500
    err = httpx.HTTPStatusError("x", request=MagicMock(), response=mock_response)
    mock_response.raise_for_status = MagicMock(side_effect=err)

    mock_client = MagicMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.geocoding_service.httpx.AsyncClient",
        return_value=mock_client,
    ):
        with pytest.raises(RuntimeError, match="PROVIDER_ERROR"):
            await resolve_with_mapbox(address="A", city="B", country=None)


@pytest.mark.asyncio
async def test_geocode_resolve_endpoint_rejects_empty_body(monkeypatch):
    monkeypatch.setattr(settings, "MAPBOX_TOKEN", "x")
    from app.api.geocoding import resolve_location

    class _U:
        id = None

    with pytest.raises(HTTPException) as ei:
        await resolve_location(
            GeocodeResolveRequest(address="", city=""), current_user=_U()
        )
    assert ei.value.status_code == 400
    assert "required" in str(ei.value.detail).lower()


@pytest.mark.asyncio
async def test_geocode_resolve_endpoint_503_without_token(monkeypatch):
    monkeypatch.setattr(settings, "MAPBOX_TOKEN", "")
    from app.api.geocoding import resolve_location

    class _U:
        id = None

    with pytest.raises(HTTPException) as ei:
        await resolve_location(
            GeocodeResolveRequest(city="Damascus"), current_user=_U()
        )
    assert ei.value.status_code == 503
    assert ei.value.detail == "Geocoding is not configured."


@pytest.mark.asyncio
async def test_geocode_resolve_endpoint_404_no_results(monkeypatch):
    monkeypatch.setattr(settings, "MAPBOX_TOKEN", "t")
    monkeypatch.setattr(settings, "EXTERNAL_SIGNALS_COST_SAVER_MODE", False)
    from app.api.geocoding import resolve_location

    class _U:
        id = None

    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json = MagicMock(return_value={"features": []})
    mock_client = MagicMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.geocoding_service.httpx.AsyncClient",
        return_value=mock_client,
    ), patch(
        "app.api.geocoding.cache_service.get",
        new=AsyncMock(return_value=None),
    ), patch(
        "app.api.geocoding.cache_service.set",
        new=AsyncMock(return_value=None),
    ), patch(
        "app.api.geocoding.tenant_cost_policy.consume_external_cost",
        new=AsyncMock(return_value=0.0),
    ):
        with pytest.raises(HTTPException) as ei:
            await resolve_location(
                GeocodeResolveRequest(city="Damascus"), current_user=_U()
            )
    assert ei.value.status_code == 404
    assert ei.value.detail == "Location not found."

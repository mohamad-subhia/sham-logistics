"""HTTP integration tests for geocoding resolve endpoint."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.schemas.geocoding import GeocodeResolveResponse

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_geocoding_resolve_success_with_mocked_mapbox(
    integration_client,
    admin_headers,
    monkeypatch,
):
    monkeypatch.setattr("app.core.config.settings.MAPBOX_TOKEN", "pk.test-token")

    mock_response = GeocodeResolveResponse(
        latitude=33.5138,
        longitude=36.2765,
        display_name="Damascus, Syria",
        source="mapbox",
        alternatives=[],
    )

    with patch(
        "app.api.geocoding.resolve_with_mapbox",
        new=AsyncMock(return_value=mock_response),
    ):
        response = await integration_client.post(
            "/api/v1/geocoding/resolve",
            json={"address": "Umayyad Square", "city": "Damascus", "country": "SY"},
            headers=admin_headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert data["latitude"] == 33.5138
    assert data["longitude"] == 36.2765
    assert "Damascus" in data["display_name"]
    assert data["source"] == "mapbox"


@pytest.mark.asyncio
async def test_geocoding_no_result_returns_404(integration_client, admin_headers, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.MAPBOX_TOKEN", "pk.test-token")

    with patch(
        "app.api.geocoding.resolve_with_mapbox",
        new=AsyncMock(side_effect=RuntimeError("NOT_FOUND")),
    ):
        response = await integration_client.post(
            "/api/v1/geocoding/resolve",
            json={"address": "Nowhere Lane", "city": "Unknown"},
            headers=admin_headers,
        )

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_geocoding_missing_config_returns_503(integration_client, admin_headers, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.MAPBOX_TOKEN", "")

    response = await integration_client.post(
        "/api/v1/geocoding/resolve",
        json={"address": "123 Main St", "city": "Damascus"},
        headers=admin_headers,
    )

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_geocoding_invalid_input_returns_422(integration_client, admin_headers, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.MAPBOX_TOKEN", "pk.test-token")

    response = await integration_client.post(
        "/api/v1/geocoding/resolve",
        json={"address": "", "city": ""},
        headers=admin_headers,
    )

    assert response.status_code == 400
    assert "required" in response.json()["detail"].lower()

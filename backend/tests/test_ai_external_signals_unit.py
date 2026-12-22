import pytest
from unittest.mock import AsyncMock

from app.ai.services.external_signals import ExternalSignalsService
from app.core.config import settings


@pytest.mark.asyncio
async def test_weather_score_uses_openweather_risk_payload(monkeypatch):
    svc = ExternalSignalsService()
    monkeypatch.setattr(settings, "OPENWEATHER_API_KEY", "test-openweather-key")
    monkeypatch.setattr(settings, "EXTERNAL_SIGNALS_COST_SAVER_MODE", False)

    async def fake_request(**kwargs):
        return {
            "weather": [{"main": "Thunderstorm", "description": "thunderstorm with rain"}],
            "wind": {"speed": 18.0},
            "visibility": 1200,
            "main": {"temp": 42.0},
            "rain": {"1h": 5.5},
        }

    monkeypatch.setattr(svc, "_request_with_retry", fake_request)
    monkeypatch.setattr(
        "app.ai.services.external_signals.tenant_cost_policy.consume_external_cost",
        AsyncMock(return_value=0.0),
    )
    score = await svc.weather_score(33.5, 36.3)
    assert 0.5 <= score <= 1.0


@pytest.mark.asyncio
async def test_traffic_level_parses_google_routes(monkeypatch):
    svc = ExternalSignalsService()
    monkeypatch.setattr(settings, "GOOGLE_MAPS_API_KEY", "test-google-key")
    monkeypatch.setattr(settings, "EXTERNAL_SIGNALS_COST_SAVER_MODE", False)

    async def fake_request(**kwargs):
        return {
            "routes": [
                {
                    "distanceMeters": 10000,
                    "staticDuration": "600s",
                    "duration": "900s",
                    "polyline": {"encodedPolyline": "abc"},
                    "travelAdvisory": {},
                }
            ]
        }

    monkeypatch.setattr(svc, "_request_with_retry", fake_request)
    monkeypatch.setattr(
        "app.ai.services.external_signals.tenant_cost_policy.allow_route_call",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        "app.ai.services.external_signals.tenant_cost_policy.consume_external_cost",
        AsyncMock(return_value=0.0),
    )
    level = await svc.traffic_level({"lat": 33.0, "lng": 36.0}, {"lat": 33.6, "lng": 36.8})
    assert 0.45 <= level <= 0.55


@pytest.mark.asyncio
async def test_failover_returns_safe_defaults(monkeypatch):
    svc = ExternalSignalsService()

    async def failing_request(**kwargs):
        return None

    monkeypatch.setattr(svc, "_request_with_retry", failing_request)
    weather = await svc.weather_score(0, 0)
    traffic = await svc.traffic_level({"lat": 0, "lng": 0}, {"lat": 1, "lng": 1})
    assert weather == 0.2
    assert traffic == 0.25


@pytest.mark.asyncio
async def test_geocode_cache_hit_skips_external_call(monkeypatch):
    svc = ExternalSignalsService()
    calls = {"count": 0}

    async def fake_get(_key):
        return {"address": "Cached Address"}

    async def fake_request(**kwargs):
        calls["count"] += 1
        return None

    monkeypatch.setattr("app.ai.services.external_signals.cache_service.get", fake_get)
    monkeypatch.setattr(svc, "_request_with_retry", fake_request)
    address = await svc.reverse_geocode(33.5138, 36.2765)
    assert address == "Cached Address"
    assert calls["count"] == 0

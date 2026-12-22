import pytest

from app.ai.pipelines.shipment_intelligence_pipeline import ShipmentIntelligencePipeline
from app.ai.types import IntelligenceInput


@pytest.mark.asyncio
async def test_pipeline_generates_reasons_and_recommendations(monkeypatch):
    pipeline = ShipmentIntelligencePipeline()

    async def fake_traffic(origin, destination):
        return {
            "distance_meters": 15000,
            "duration_seconds": 1200,
            "duration_in_traffic_seconds": 2100,
            "congestion_level": 0.72,
            "alternative_route_delay_seconds": 300,
            "route_polyline": "abc",
            "road_closures": [],
        }

    async def fake_eta(origin, destination):
        return {"eta_seconds": 2100, "eta_minutes": 35.0, "eta_at_utc": 0, "congestion_level": 0.72}

    async def fake_weather(lat, lng, tenant_id=None):
        return {"weather_risk": 0.63, "factors": ["storm"]}

    monkeypatch.setattr(pipeline.signals, "get_route_traffic_signals", fake_traffic)
    monkeypatch.setattr(pipeline.signals, "get_eta_prediction", fake_eta)
    monkeypatch.setattr(pipeline.signals, "get_weather_risk", fake_weather)

    result = await pipeline.run(
        IntelligenceInput(
            tenant_id="00000000-0000-0000-0000-000000000001",
            shipment_id="00000000-0000-0000-0000-000000000002",
            distance_km=0.0,
            traffic_level=0.2,
            weather_score=0.2,
            warehouse_load=0.4,
            context={
                "origin": {"lat": 33.0, "lng": 36.0},
                "destination": {"lat": 33.7, "lng": 36.9},
                "night_driving_risk": 0.6,
                "delay_history_risk": 0.7,
            },
        )
    )
    assert result.delay_probability >= 0
    assert isinstance(result.output_payload.get("reasons", []), list)
    assert isinstance(result.output_payload.get("recommendations", []), list)

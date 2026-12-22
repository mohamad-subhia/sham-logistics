import pytest

from app.ai.types import IntelligenceInput
from app.ai.scoring.risk_engine import compute_local_intelligence
from app.ai.providers.fallback_provider import ProviderChain


def test_local_risk_engine_outputs_bounded_scores():
    result = compute_local_intelligence(
        IntelligenceInput(
            tenant_id="00000000-0000-0000-0000-000000000001",
            shipment_id="00000000-0000-0000-0000-000000000002",
            distance_km=210.0,
            traffic_level=0.7,
            weather_score=0.5,
            warehouse_load=0.4,
            border_congestion=0.3,
        )
    )
    assert 0 <= result.risk_score <= 1
    assert 0 <= result.delay_probability <= 1
    assert 0 <= result.anomaly_score <= 1
    assert len(result.factors) >= 1


@pytest.mark.asyncio
async def test_provider_chain_falls_back_to_local():
    chain = ProviderChain()
    result = await chain.analyze(
        IntelligenceInput(
            tenant_id="00000000-0000-0000-0000-000000000001",
            shipment_id="00000000-0000-0000-0000-000000000002",
            distance_km=10.0,
            traffic_level=0.2,
            weather_score=0.1,
            warehouse_load=0.2,
        )
    )
    assert result.provider == "local"
    assert result.model == "weighted-logistics-v1"

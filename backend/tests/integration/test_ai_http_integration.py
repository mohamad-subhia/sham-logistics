from __future__ import annotations

from datetime import datetime, timezone, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select, func

from app.models.ai_analysis import AIAnalysis
from app.models.shipment import Shipment
from tests.integration.helpers import create_shipment_via_service, tracking_location_payload

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_ai_analyses_endpoint_returns_tenant_scoped_data(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user,
    admin_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
    )
    db_session.add(
        AIAnalysis(
            id=uuid4(),
            tenant_id=test_tenant.id,
            shipment_id=shipment.id,
            analysis_type="shipment_risk",
            provider="local",
            model_name="weighted-logistics-v1",
            risk_score=0.44,
            delay_probability=0.39,
            anomaly_score=0.12,
            confidence_score=0.81,
            explanation="integration seeded analysis",
            factors=[{"name": "traffic", "impact": 0.4}],
            analyzed_at=datetime.now(timezone.utc),
            input_payload={},
            output_payload={},
            cost_usd=0.0,
        )
    )
    await db_session.flush()

    resp = await integration_client.get("/api/v1/ai/analyses", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["total"] >= 1
    assert any(item["shipment_id"] == str(shipment.id) for item in payload["items"])


@pytest.mark.asyncio
async def test_ai_cost_summary_endpoint(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user,
    admin_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
    )
    db_session.add(
        AIAnalysis(
            id=uuid4(),
            tenant_id=test_tenant.id,
            shipment_id=shipment.id,
            analysis_type="shipment_risk",
            provider="openai",
            model_name="gpt-4.1-mini",
            risk_score=0.42,
            delay_probability=0.37,
            anomaly_score=0.05,
            confidence_score=0.91,
            explanation="integration seeded cost",
            factors=[],
            analyzed_at=datetime.now(timezone.utc),
            input_payload={},
            output_payload={},
            cost_usd=0.0123,
        )
    )
    await db_session.flush()

    resp = await integration_client.get("/api/v1/ai/cost-summary", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["total_analyses"] >= 1
    assert payload["total_cost_usd"] >= 0.0123
    assert any(item["provider"] == "openai" for item in payload["breakdown"])


@pytest.mark.asyncio
async def test_tracking_update_creates_ai_analysis_record(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user,
    test_driver_user,
    driver_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
        driver_id=test_driver_user.id,
    )
    payload = tracking_location_payload(shipment.id)
    response = await integration_client.post(
        "/api/v1/tracking/location",
        json=payload,
        headers=driver_headers,
    )
    assert response.status_code == 201, response.text

    analyses_count = await db_session.scalar(
        select(func.count())
        .select_from(AIAnalysis)
        .where(
            AIAnalysis.tenant_id == test_tenant.id,
            AIAnalysis.shipment_id == shipment.id,
        )
    )
    assert int(analyses_count or 0) >= 1

    refreshed = await db_session.get(Shipment, shipment.id)
    assert refreshed is not None
    assert float(refreshed.ai_risk_score or 0) >= 0
    assert float(refreshed.ai_delay_probability or 0) >= 0


@pytest.mark.asyncio
async def test_ai_cost_trend_endpoint(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user,
    admin_headers,
):
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
    )
    db_session.add(
        AIAnalysis(
            id=uuid4(),
            tenant_id=test_tenant.id,
            shipment_id=shipment.id,
            analysis_type="shipment_risk",
            provider="openai",
            model_name="gpt-4.1-mini",
            risk_score=0.52,
            delay_probability=0.41,
            anomaly_score=0.09,
            confidence_score=0.88,
            explanation="trend seed",
            factors=[],
            analyzed_at=datetime.now(timezone.utc),
            input_payload={},
            output_payload={},
            cost_usd=0.0042,
        )
    )
    await db_session.flush()

    resp = await integration_client.get(
        "/api/v1/ai/cost-trend",
        params={"period_days": 30, "bucket": "day"},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["bucket"] == "day"
    assert payload["period_days"] == 30
    assert isinstance(payload["points"], list)

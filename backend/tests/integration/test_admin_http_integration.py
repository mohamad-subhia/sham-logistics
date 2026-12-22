"""HTTP integration smoke tests for platform admin routes."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_platform_admin_can_access_admin_health_or_tenants_if_endpoint_exists(
    integration_client,
    super_admin_headers,
):
    tenants_resp = await integration_client.get(
        "/api/v1/admin/tenants",
        headers=super_admin_headers,
    )
    assert tenants_resp.status_code == 200
    data = tenants_resp.json()
    assert "tenants" in data
    assert "total" in data

    health_resp = await integration_client.get(
        "/api/v1/admin/system/health",
        headers=super_admin_headers,
    )
    assert health_resp.status_code == 200
    health = health_resp.json()
    assert health["status"] == "healthy"
    assert "system" in health

    ai_costs_resp = await integration_client.get(
        "/api/v1/admin/platform/analytics/ai-costs",
        headers=super_admin_headers,
    )
    assert ai_costs_resp.status_code == 200
    ai_costs = ai_costs_resp.json()
    assert "total_cost_usd" in ai_costs
    assert "top_tenants" in ai_costs
    ai_trend_resp = await integration_client.get(
        "/api/v1/admin/platform/analytics/ai-costs/trend",
        headers=super_admin_headers,
    )
    assert ai_trend_resp.status_code == 200
    ai_trend = ai_trend_resp.json()
    assert "points" in ai_trend
    reset_resp = await integration_client.post(
        "/api/v1/admin/platform/analytics/ai-usage-live/reset",
        params={"tenant_id": "00000000-0000-0000-0000-000000000001"},
        headers=super_admin_headers,
    )
    # tenant may not exist in redis usage state, but endpoint should still succeed in dev
    assert reset_resp.status_code == 200


@pytest.mark.asyncio
async def test_tenant_admin_cannot_access_platform_admin_endpoint(
    integration_client,
    admin_headers,
):
    response = await integration_client.get(
        "/api/v1/admin/tenants",
        headers=admin_headers,
    )
    assert response.status_code == 403
    ai_costs = await integration_client.get(
        "/api/v1/admin/platform/analytics/ai-costs",
        headers=admin_headers,
    )
    assert ai_costs.status_code == 403


@pytest.mark.asyncio
async def test_driver_customer_cannot_access_admin_endpoint(
    integration_client,
    driver_headers,
    customer_headers,
):
    for headers in (driver_headers, customer_headers):
        tenants = await integration_client.get(
            "/api/v1/admin/tenants",
            headers=headers,
        )
        assert tenants.status_code == 403

        health = await integration_client.get(
            "/api/v1/admin/system/health",
            headers=headers,
        )
        assert health.status_code == 403

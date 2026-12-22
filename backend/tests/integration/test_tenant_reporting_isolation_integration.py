"""Tenant isolation for reporting endpoints (Phase 15 governance)."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_org_admin_cannot_access_platform_revenue(
    integration_client,
    admin_headers,
):
    response = await integration_client.get(
        "/api/v1/analytics/revenue",
        headers=admin_headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_tenant_reports_summary_scoped_to_tenant(
    integration_client,
    admin_headers,
):
    response = await integration_client.get(
        "/api/v1/analytics/reports/summary",
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["scope"] == "tenant"
    assert "tenant_id" in body
    assert "users_total" in body


@pytest.mark.asyncio
async def test_tenant_revenue_scoped_to_tenant(
    integration_client,
    admin_headers,
):
    response = await integration_client.get(
        "/api/v1/analytics/tenant/revenue",
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["scope"] == "tenant"
    assert "tenant_id" in body


@pytest.mark.asyncio
async def test_super_admin_can_access_platform_revenue(
    integration_client,
    super_admin_headers,
):
    response = await integration_client.get(
        "/api/v1/analytics/revenue",
        headers=super_admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["scope"] == "platform"

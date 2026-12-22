"""HTTP integration tests for warehouse CRUD and tenant boundaries."""

from __future__ import annotations

import pytest

from app.models.user import User, UserRole
from tests.integration.helpers import (
    auth_headers_for_user,
    create_shipment_via_service,
    create_tenant,
    create_warehouse,
    warehouse_create_payload,
)

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_admin_can_create_warehouse(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
):
    payload = warehouse_create_payload(name="North Hub")
    response = await integration_client.post(
        "/api/v1/warehouses",
        json=payload,
        headers=admin_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == payload["name"]
    assert data["address"] == payload["address"]
    assert data["city"] == payload["city"]
    assert data["country"] == payload["country"]
    assert data["capacity"] == payload["capacity"]
    assert data["is_active"] is True

    detail = await integration_client.get(
        f"/api/v1/warehouses/{data['id']}",
        headers=admin_headers,
    )
    assert detail.status_code == 200
    assert detail.json()["name"] == payload["name"]


@pytest.mark.asyncio
async def test_admin_can_list_warehouses_for_tenant(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
):
    await create_warehouse(db_session, test_tenant.id, name="WH-A")
    await create_warehouse(db_session, test_tenant.id, name="WH-B")
    other_tenant = await create_tenant(db_session, name="Other Tenant WH")
    await create_warehouse(db_session, other_tenant.id, name="Foreign WH")

    response = await integration_client.get(
        "/api/v1/warehouses",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    names = {item["name"] for item in data["items"]}
    assert "WH-A" in names
    assert "WH-B" in names
    assert "Foreign WH" not in names
    assert data["total"] >= 2


@pytest.mark.asyncio
async def test_admin_can_update_warehouse(
    integration_client,
    db_session,
    test_tenant,
    admin_headers,
):
    wh = await create_warehouse(db_session, test_tenant.id, name="Before Update")

    response = await integration_client.patch(
        f"/api/v1/warehouses/{wh.id}",
        json={"name": "After Update", "city": "Homs"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "After Update"
    assert data["city"] == "Homs"


@pytest.mark.asyncio
async def test_warehouse_staff_can_view_but_not_manage(
    integration_client,
    db_session,
    test_tenant,
    warehouse_staff_headers,
    admin_headers,
):
    wh = await create_warehouse(db_session, test_tenant.id, name="Staff View WH")
    payload = warehouse_create_payload(name="Staff Cannot Create")

    list_resp = await integration_client.get(
        "/api/v1/warehouses",
        headers=warehouse_staff_headers,
    )
    assert list_resp.status_code == 200
    assert any(item["id"] == str(wh.id) for item in list_resp.json()["items"])

    create_resp = await integration_client.post(
        "/api/v1/warehouses",
        json=payload,
        headers=warehouse_staff_headers,
    )
    assert create_resp.status_code == 403

    patch_resp = await integration_client.patch(
        f"/api/v1/warehouses/{wh.id}",
        json={"name": "Blocked"},
        headers=warehouse_staff_headers,
    )
    assert patch_resp.status_code == 403

    delete_resp = await integration_client.delete(
        f"/api/v1/warehouses/{wh.id}",
        headers=warehouse_staff_headers,
    )
    assert delete_resp.status_code == 403

    still_there = await integration_client.get(
        f"/api/v1/warehouses/{wh.id}",
        headers=admin_headers,
    )
    assert still_there.status_code == 200


@pytest.mark.asyncio
async def test_wrong_tenant_warehouse_not_visible(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    tenant_b = await create_tenant(db_session, name="Tenant B Warehouse")
    warehouse_b = await create_warehouse(db_session, tenant_b.id, name="Tenant B WH")
    headers = auth_headers_for_user(test_admin_user)

    get_resp = await integration_client.get(
        f"/api/v1/warehouses/{warehouse_b.id}",
        headers=headers,
    )
    assert get_resp.status_code == 404

    patch_resp = await integration_client.patch(
        f"/api/v1/warehouses/{warehouse_b.id}",
        json={"name": "Hijack"},
        headers=headers,
    )
    assert patch_resp.status_code == 404


@pytest.mark.asyncio
async def test_deactivate_warehouse_with_active_shipments_conflict(
    integration_client,
    db_session,
    test_tenant,
    test_customer_user: User,
    admin_headers,
):
    wh = await create_warehouse(db_session, test_tenant.id, name="Active WH")
    await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=test_customer_user.id,
        warehouse_id=wh.id,
    )

    response = await integration_client.delete(
        f"/api/v1/warehouses/{wh.id}",
        headers=admin_headers,
    )

    assert response.status_code == 409
    assert "active shipments" in response.json()["detail"].lower()

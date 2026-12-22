"""Phase 13 warehouse operations integration tests."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models.audit_log import AuditLog
from app.models.shipment import ShipmentStatus
from app.models.user import User, UserRole
from app.models.warehouse_operations import WarehouseActivity
from tests.integration.helpers import (
    auth_headers_for_user,
    create_shipment_via_service,
    create_user,
    create_warehouse,
)

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_receive_shipment_workflow_writes_audit(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    wh = await create_warehouse(db_session, test_tenant.id)
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=customer.id,
        warehouse_id=wh.id,
    )
    shipment.status = ShipmentStatus.CREATED
    await db_session.flush()

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post(
        "/api/v1/warehouse-ops/operations/receive",
        json={"warehouse_id": str(wh.id), "shipment_id": str(shipment.id)},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "picked_up"

    audit = await db_session.scalar(
        select(AuditLog)
        .where(
            AuditLog.action == "warehouse_receive",
            AuditLog.tenant_id == test_tenant.id,
        )
        .limit(1)
    )
    assert audit is not None


@pytest.mark.asyncio
async def test_scan_verify_creates_activity(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    wh = await create_warehouse(db_session, test_tenant.id)
    customer = await create_user(db_session, tenant_id=test_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=test_tenant.id,
        customer_id=customer.id,
        warehouse_id=wh.id,
    )
    await db_session.flush()

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post(
        "/api/v1/warehouse-ops/scan/verify",
        json={
            "warehouse_id": str(wh.id),
            "tracking_number": shipment.tracking_number,
        },
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["verified"] is True

    activity = await db_session.scalar(
        select(WarehouseActivity).where(
            WarehouseActivity.tenant_id == test_tenant.id,
            WarehouseActivity.scan_code == shipment.tracking_number,
        )
    )
    assert activity is not None


@pytest.mark.asyncio
async def test_warehouse_staff_can_view_staff_dashboard(
    integration_client,
    db_session,
    test_tenant,
):
    staff = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.WAREHOUSE_STAFF,
    )
    await db_session.flush()
    headers = auth_headers_for_user(staff)

    response = await integration_client.get(
        "/api/v1/warehouse-ops/dashboard/staff",
        headers=headers,
    )
    assert response.status_code == 200
    assert "assigned_tasks" in response.json()


@pytest.mark.asyncio
async def test_customer_cannot_access_warehouse_ops(
    integration_client,
    db_session,
    test_tenant,
):
    customer = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.CUSTOMER,
    )
    await db_session.flush()
    headers = auth_headers_for_user(customer)

    response = await integration_client.get(
        "/api/v1/warehouse-ops/dashboard/manager",
        headers=headers,
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_tenant_isolation_on_scan_lookup(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    from tests.integration.helpers import create_tenant

    other_tenant = await create_tenant(db_session)
    wh = await create_warehouse(db_session, other_tenant.id)
    customer = await create_user(db_session, tenant_id=other_tenant.id, role=UserRole.CUSTOMER)
    shipment = await create_shipment_via_service(
        db_session,
        tenant_id=other_tenant.id,
        customer_id=customer.id,
        warehouse_id=wh.id,
    )
    await db_session.flush()

    headers = auth_headers_for_user(test_admin_user)
    response = await integration_client.post(
        "/api/v1/warehouse-ops/scan/lookup",
        json={"tracking_number": shipment.tracking_number},
        headers=headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_manager_dashboard_returns_kpis(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    await create_warehouse(db_session, test_tenant.id)
    await db_session.flush()
    headers = auth_headers_for_user(test_admin_user)

    response = await integration_client.get(
        "/api/v1/warehouse-ops/dashboard/manager",
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert "inbound_shipments" in data
    assert "alerts" in data
    assert "assigned_staff" in data


@pytest.mark.asyncio
async def test_create_task_and_complete(
    integration_client,
    db_session,
    test_tenant,
    test_admin_user: User,
):
    wh = await create_warehouse(db_session, test_tenant.id)
    staff = await create_user(
        db_session,
        tenant_id=test_tenant.id,
        role=UserRole.WAREHOUSE_STAFF,
    )
    await db_session.flush()
    headers = auth_headers_for_user(test_admin_user)

    create_resp = await integration_client.post(
        "/api/v1/warehouse-ops/tasks",
        json={
            "warehouse_id": str(wh.id),
            "task_type": "receive",
            "title": "Receive inbound pallet",
            "assigned_to_user_id": str(staff.id),
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    task_id = create_resp.json()["id"]

    complete_resp = await integration_client.patch(
        f"/api/v1/warehouse-ops/tasks/{task_id}",
        json={"status": "completed"},
        headers=headers,
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "completed"

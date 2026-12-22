"""Billing plan pricing constants, API mapping, and Stripe checkout amounts."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, Mock, patch
from uuid import uuid4

import pytest

from app.api.billing import _plan_to_response
from app.models.billing import BillingPlanModel
from app.models.tenant import BillingPlan
from app.services.billing_service import billing_service


def test_plan_prices_match_frontend_usd_display():
    assert billing_service.PLAN_PRICES["free"]["monthly"] == 0
    assert billing_service.PLAN_PRICES["free"]["yearly"] == 0
    assert billing_service.PLAN_PRICES["pro"]["monthly"] == 2900
    assert billing_service.PLAN_PRICES["pro"]["yearly"] == 29000
    assert billing_service.PLAN_PRICES["enterprise"]["monthly"] == 14900
    assert billing_service.PLAN_PRICES["enterprise"]["yearly"] == 149000


def test_plan_price_dollars_helpers():
    assert billing_service.plan_price_dollars("pro", "monthly") == 29.0
    assert billing_service.plan_price_dollars("pro", "yearly") == 290.0
    assert billing_service.plan_price_dollars("enterprise", "monthly") == 149.0
    assert billing_service.plan_price_dollars("enterprise", "yearly") == 1490.0


def test_plan_to_response_uses_canonical_prices_not_stale_db_values():
    plan = BillingPlanModel(
        id=uuid4(),
        name="Pro",
        plan_type=BillingPlan.PRO,
        price_monthly=99.0,
        price_yearly=990.0,
        max_shipments=1000,
        max_users=50,
        max_ai_requests=1000,
        features=["advanced_tracking"],
        is_active=True,
    )
    response = _plan_to_response(plan)
    assert response.price_monthly == 29.0
    assert response.price_yearly == 290.0
    assert response.max_shipments == 2000
    assert response.max_users == 25
    assert response.max_ai_requests == 500


@pytest.mark.asyncio
async def test_checkout_monthly_pro_uses_2900_cents():
    tenant_id = uuid4()
    plan_id = uuid4()
    db = AsyncMock()

    plan = MagicMock()
    plan.id = plan_id
    plan.name = "Professional Plan"
    plan.plan_type = BillingPlan.PRO

    tenant = MagicMock()
    tenant.name = "Acme Logistics"

    plan_result = MagicMock()
    plan_result.scalar_one_or_none.return_value = plan
    tenant_result = MagicMock()
    tenant_result.scalar_one_or_none.return_value = tenant
    sub_result = MagicMock()
    sub_result.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(side_effect=[plan_result, tenant_result, sub_result])

    captured: dict = {}

    def fake_session_create(**kwargs):
        captured.update(kwargs)
        return Mock(
            id="cs_test",
            url="https://checkout.stripe.com/test",
            expires_at=int(datetime.now(timezone.utc).timestamp()) + 3600,
        )

    with patch("stripe.Customer.create", return_value=Mock(id="cus_test")), patch(
        "stripe.checkout.Session.create", side_effect=fake_session_create
    ):
        await billing_service.create_checkout_session(
            db,
            tenant_id,
            plan_id,
            "monthly",
            "https://app.example.com/billing?success=1",
            "https://app.example.com/billing?cancelled=1",
        )

    line_item = captured["line_items"][0]
    assert line_item["price_data"]["currency"] == "usd"
    assert line_item["price_data"]["unit_amount"] == 2900
    assert line_item["price_data"]["recurring"]["interval"] == "month"


@pytest.mark.asyncio
async def test_checkout_yearly_enterprise_uses_149000_cents():
    tenant_id = uuid4()
    plan_id = uuid4()
    db = AsyncMock()

    plan = MagicMock()
    plan.id = plan_id
    plan.name = "Enterprise Plan"
    plan.plan_type = BillingPlan.ENTERPRISE

    tenant = MagicMock()
    tenant.name = "Global Freight"

    plan_result = MagicMock()
    plan_result.scalar_one_or_none.return_value = plan
    tenant_result = MagicMock()
    tenant_result.scalar_one_or_none.return_value = tenant
    sub_result = MagicMock()
    sub_result.scalar_one_or_none.return_value = MagicMock(stripe_customer_id="cus_existing")

    db.execute = AsyncMock(side_effect=[plan_result, tenant_result, sub_result])

    captured: dict = {}

    def fake_session_create(**kwargs):
        captured.update(kwargs)
        return Mock(
            id="cs_test",
            url="https://checkout.stripe.com/test",
            expires_at=int(datetime.now(timezone.utc).timestamp()) + 3600,
        )

    with patch("stripe.checkout.Session.create", side_effect=fake_session_create):
        await billing_service.create_checkout_session(
            db,
            tenant_id,
            plan_id,
            "yearly",
            "https://app.example.com/billing?success=1",
            "https://app.example.com/billing?cancelled=1",
        )

    line_item = captured["line_items"][0]
    assert line_item["price_data"]["unit_amount"] == 149000
    assert line_item["price_data"]["recurring"]["interval"] == "year"

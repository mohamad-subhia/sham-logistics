"""HTTP integration tests for Stripe webhook signature and idempotency."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import pytest
import stripe
from sqlalchemy import func, select

from app.models.billing import BillingPlanModel, Subscription, SubscriptionStatus
from app.models.stripe_webhook_event import StripeWebhookEvent
from app.models.tenant import BillingPlan, Tenant
from app.services.billing_service import billing_service

pytestmark = pytest.mark.integration

SECRET_MARKERS = ("whsec_", "sk_live", "sk_test_secret", "STRIPE_WEBHOOK_SECRET")


@pytest.mark.asyncio
async def test_stripe_webhook_valid_checkout_completed_updates_subscription(
    integration_client,
    db_session,
    test_tenant: Tenant,
):
    await billing_service.seed_plans(db_session)
    plan = (
        await db_session.execute(
            select(BillingPlanModel).where(BillingPlanModel.plan_type == BillingPlan.PRO)
        )
    ).scalar_one()

    event_id = f"evt_http_checkout_{test_tenant.id.hex[:8]}"
    event = {
        "id": event_id,
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_http_test",
                "customer": "cus_http_test",
                "subscription": "sub_http_test",
                "metadata": {
                    "tenant_id": str(test_tenant.id),
                    "plan_id": str(plan.id),
                    "billing_cycle": "monthly",
                },
            }
        },
    }

    with patch("stripe.Webhook.construct_event") as mock_construct, patch(
        "stripe.Customer.create"
    ) as mock_customer, patch("stripe.Subscription.retrieve") as mock_sub:
        mock_construct.return_value = event
        mock_customer.return_value = Mock(id="cus_http_test")
        mock_sub.return_value = Mock(
            current_period_start=int(datetime.now(timezone.utc).timestamp()),
            current_period_end=int(
                (datetime.now(timezone.utc) + timedelta(days=30)).timestamp()
            ),
        )

        response = await integration_client.post(
            "/api/v1/billing/webhook/stripe",
            content=b'{"id":"evt"}',
            headers={"stripe-signature": "sig_valid_test"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["received"] is True
    assert body["result"]["status"] == "success"

    sub = (
        await db_session.execute(
            select(Subscription).where(Subscription.tenant_id == test_tenant.id)
        )
    ).scalar_one_or_none()
    assert sub is not None
    assert sub.status == SubscriptionStatus.ACTIVE
    assert sub.stripe_subscription_id == "sub_http_test"

    row = (
        await db_session.execute(
            select(StripeWebhookEvent).where(
                StripeWebhookEvent.stripe_event_id == event_id
            )
        )
    ).scalar_one_or_none()
    assert row is not None
    assert row.event_type == "checkout.session.completed"


@pytest.mark.asyncio
async def test_stripe_webhook_duplicate_event_id_is_idempotent(
    integration_client,
    db_session,
    test_tenant: Tenant,
):
    await billing_service.seed_plans(db_session)
    plan = (
        await db_session.execute(
            select(BillingPlanModel).where(BillingPlanModel.plan_type == BillingPlan.PRO)
        )
    ).scalar_one()

    event_id = f"evt_http_dup_{test_tenant.id.hex[:8]}"
    event = {
        "id": event_id,
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_dup",
                "customer": "cus_dup",
                "subscription": "sub_dup",
                "metadata": {
                    "tenant_id": str(test_tenant.id),
                    "plan_id": str(plan.id),
                    "billing_cycle": "monthly",
                },
            }
        },
    }

    with patch("stripe.Webhook.construct_event") as mock_construct, patch(
        "stripe.Customer.create"
    ), patch("stripe.Subscription.retrieve") as mock_sub:
        mock_construct.return_value = event
        mock_sub.return_value = Mock(
            current_period_start=int(datetime.now(timezone.utc).timestamp()),
            current_period_end=int(
                (datetime.now(timezone.utc) + timedelta(days=30)).timestamp()
            ),
        )

        first = await integration_client.post(
            "/api/v1/billing/webhook/stripe",
            content=b"{}",
            headers={"stripe-signature": "sig_dup_1"},
        )
        second = await integration_client.post(
            "/api/v1/billing/webhook/stripe",
            content=b"{}",
            headers={"stripe-signature": "sig_dup_2"},
        )

    assert first.status_code == 200
    assert first.json()["result"]["status"] == "success"
    assert second.status_code == 200
    assert second.json()["result"]["status"] == "duplicate"

    count = await db_session.scalar(
        select(func.count())
        .select_from(StripeWebhookEvent)
        .where(StripeWebhookEvent.stripe_event_id == event_id)
    )
    assert count == 1


@pytest.mark.asyncio
async def test_stripe_webhook_invalid_signature_rejected(
    integration_client,
    db_session,
    test_tenant: Tenant,
):
    await billing_service.seed_plans(db_session)
    sub_before = (
        await db_session.execute(
            select(Subscription).where(Subscription.tenant_id == test_tenant.id)
        )
    ).scalar_one_or_none()

    with patch("stripe.Webhook.construct_event") as mock_construct:
        mock_construct.side_effect = stripe.error.SignatureVerificationError(
            "Invalid signature", sig_header="bad"
        )

        response = await integration_client.post(
            "/api/v1/billing/webhook/stripe",
            content=b"{}",
            headers={"stripe-signature": "invalid_sig"},
        )

    assert response.status_code == 400
    assert "signature" in response.json()["detail"].lower()

    sub_after = (
        await db_session.execute(
            select(Subscription).where(Subscription.tenant_id == test_tenant.id)
        )
    ).scalar_one_or_none()
    assert sub_after == sub_before

    webhook_count = await db_session.scalar(select(func.count()).select_from(StripeWebhookEvent))
    assert webhook_count == 0


@pytest.mark.asyncio
async def test_stripe_webhook_error_is_sanitized(
    integration_client,
    db_session,
):
    event_id = "evt_http_error_sanitize"
    event = {
        "id": event_id,
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_bad",
                "customer": "cus_bad",
                "subscription": "sub_bad",
                "metadata": {},
            }
        },
    }

    with patch("stripe.Webhook.construct_event") as mock_construct:
        mock_construct.return_value = event

        response = await integration_client.post(
            "/api/v1/billing/webhook/stripe",
            content=b"{}",
            headers={"stripe-signature": "sig_error"},
        )

    assert response.status_code == 200
    text = response.text
    for marker in SECRET_MARKERS:
        assert marker not in text
    assert "traceback" not in text.lower()

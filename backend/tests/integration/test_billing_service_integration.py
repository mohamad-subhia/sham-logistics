"""
Billing service integration tests (PostgreSQL + Stripe mocks).

Requires TEST_DATABASE_URL and tests/integration/conftest.py fixtures.
Stripe API calls are mocked — no real credentials needed.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.services.billing_service import billing_service
from app.models.billing import BillingPlanModel, Subscription, SubscriptionStatus
from app.models.tenant import BillingPlan, Tenant

pytestmark = pytest.mark.integration


class TestBillingServiceIntegration:
    """DB integration tests for BillingService."""

    @pytest.mark.asyncio
    async def test_seed_plans(self, db: AsyncSession):
        await billing_service.seed_plans(db)

        result = await db.execute(select(BillingPlanModel))
        plans = result.scalars().all()

        assert len(plans) >= 3
        plan_names = {p.plan_type.value for p in plans}
        assert plan_names >= {"free", "pro", "enterprise"}

    @pytest.mark.asyncio
    async def test_get_usage_free_plan(self, db: AsyncSession, tenant_id):
        await billing_service.seed_plans(db)

        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.FREE
            )
        )
        plan = plan_result.scalar_one()

        subscription = Subscription(
            tenant_id=tenant_id,
            plan_id=plan.id,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            monthly_price=0,
            auto_renew=True,
            shipments_used=25,
            ai_requests_used=50,
        )
        db.add(subscription)
        await db.commit()

        usage = await billing_service.get_usage(db, tenant_id)

        assert usage.shipments_used == 25
        assert usage.ai_requests_used == 50
        assert usage.shipments_limit == 100
        assert usage.ai_requests_limit == 10

    @pytest.mark.asyncio
    async def test_increment_usage_within_limit(self, db: AsyncSession, tenant_id):
        await billing_service.seed_plans(db)

        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.PRO
            )
        )
        plan = plan_result.scalar_one()

        subscription = Subscription(
            tenant_id=tenant_id,
            plan_id=plan.id,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            monthly_price=29,
            auto_renew=True,
            shipments_used=100,
            ai_requests_used=200,
        )
        db.add(subscription)
        await db.commit()

        success = await billing_service.increment_usage(
            db, tenant_id, "shipment", amount=10
        )

        assert success is True
        subscription = await db.get(Subscription, subscription.id)
        assert subscription.shipments_used == 110

    @pytest.mark.asyncio
    async def test_increment_usage_exceeds_limit(self, db: AsyncSession, tenant_id):
        await billing_service.seed_plans(db)

        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.FREE
            )
        )
        plan = plan_result.scalar_one()

        subscription = Subscription(
            tenant_id=tenant_id,
            plan_id=plan.id,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            monthly_price=0,
            auto_renew=True,
            shipments_used=98,
            ai_requests_used=95,
        )
        db.add(subscription)
        await db.commit()

        success = await billing_service.increment_usage(
            db, tenant_id, "shipment", amount=3
        )

        assert success is False

    @pytest.mark.asyncio
    async def test_check_limit_unlimited_plan(self, db: AsyncSession, tenant_id):
        await billing_service.seed_plans(db)

        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.ENTERPRISE
            )
        )
        plan = plan_result.scalar_one()

        subscription = Subscription(
            tenant_id=tenant_id,
            plan_id=plan.id,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            monthly_price=149,
            auto_renew=True,
            shipments_used=999999,
            ai_requests_used=999999,
        )
        db.add(subscription)
        await db.commit()

        can_use = await billing_service.check_limit(db, tenant_id, "shipment")

        assert can_use is True

    @pytest.mark.asyncio
    async def test_cancel_subscription(self, db: AsyncSession, tenant_id):
        await billing_service.seed_plans(db)

        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.PRO
            )
        )
        plan = plan_result.scalar_one()

        subscription = Subscription(
            tenant_id=tenant_id,
            plan_id=plan.id,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            monthly_price=29,
            auto_renew=True,
            shipments_used=100,
            ai_requests_used=200,
        )
        db.add(subscription)
        await db.commit()

        result = await billing_service.cancel_subscription(db, tenant_id)

        assert result["status"] == "success"
        sub = await db.get(Subscription, subscription.id)
        assert sub.status == SubscriptionStatus.CANCELLED
        assert sub.auto_renew is False

    @pytest.mark.asyncio
    async def test_reactivate_subscription(self, db: AsyncSession, tenant_id):
        await billing_service.seed_plans(db)

        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.PRO
            )
        )
        plan = plan_result.scalar_one()

        subscription = Subscription(
            tenant_id=tenant_id,
            plan_id=plan.id,
            status=SubscriptionStatus.CANCELLED,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            monthly_price=29,
            auto_renew=False,
            shipments_used=100,
            ai_requests_used=200,
        )
        db.add(subscription)
        await db.commit()

        result = await billing_service.reactivate_subscription(db, tenant_id)

        assert result["status"] == "success"
        sub = await db.get(Subscription, subscription.id)
        assert sub.status == SubscriptionStatus.ACTIVE
        assert sub.auto_renew is True

    @pytest.mark.asyncio
    async def test_handle_webhook_checkout_completed(
        self, db: AsyncSession, test_tenant: Tenant
    ):
        tenant_id = test_tenant.id
        await billing_service.seed_plans(db)

        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.PRO
            )
        )
        plan = plan_result.scalar_one()

        with patch("stripe.Customer.create") as mock_create_customer, patch(
            "stripe.Subscription.retrieve"
        ) as mock_retrieve_sub:
            mock_create_customer.return_value = Mock(id="cus_test123")
            stripe_sub = Mock(
                current_period_start=int(datetime.now(timezone.utc).timestamp()),
                current_period_end=int(
                    (datetime.now(timezone.utc) + timedelta(days=30)).timestamp()
                ),
            )
            mock_retrieve_sub.return_value = stripe_sub

            event = {
                "id": "evt_test_checkout_completed",
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "id": "cs_test123",
                        "customer": "cus_test123",
                        "subscription": "sub_test123",
                        "metadata": {
                            "tenant_id": str(tenant_id),
                            "plan_id": str(plan.id),
                            "billing_cycle": "monthly",
                        },
                    }
                },
            }

            with patch("stripe.Webhook.construct_event") as mock_construct:
                mock_construct.return_value = event

                result = await billing_service.handle_webhook(
                    db, b"payload", "sig_test"
                )

                assert result["status"] == "success"

                sub_result = await db.execute(
                    select(Subscription).where(Subscription.tenant_id == tenant_id)
                )
                subscription = sub_result.scalar_one()
                assert subscription.status == SubscriptionStatus.ACTIVE
                assert subscription.stripe_subscription_id == "sub_test123"

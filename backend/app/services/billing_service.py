import json
import stripe
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, and_
from uuid import UUID

from app.core.config import settings
from app.models.billing import (
    BillingPlanModel,
    Subscription,
    BillingEvent,
    SubscriptionStatus,
)
from app.models.stripe_webhook_event import StripeWebhookEvent
from app.models.tenant import Tenant, BillingPlan
from app.schemas.billing import (
    CheckoutSessionResponse,
    SubscriptionResponse,
    UsageResponse,
)

logger = logging.getLogger(__name__)

# Configure Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY


class StripeNotConfiguredError(Exception):
    """Raised when STRIPE_SECRET_KEY is missing."""


class BillingPortalUnavailableError(Exception):
    """Raised when the tenant subscription has no Stripe customer."""


class BillingService:
    """Production-grade Stripe billing integration for Sham Logistics."""

    @staticmethod
    def apply_plan_to_tenant(tenant: Tenant, plan_key: str) -> None:
        """Apply catalog plan limits to a tenant row (platform/onboarding)."""
        limits = BillingService.PLAN_LIMITS.get(plan_key, BillingService.PLAN_LIMITS["free"])
        tenant.plan = BillingPlan(plan_key)
        tenant.max_shipments = limits["max_shipments"] if limits["max_shipments"] > 0 else 999_999
        tenant.max_users = limits["max_users"] if limits["max_users"] > 0 else 999_999
        tenant.ai_enabled = plan_key != "free"
        tenant.real_time_tracking = bool(limits.get("real_time_tracking"))

    # Pricing in cents (Stripe's standard) — must match frontend display prices.
    PLAN_PRICES = {
        "free": {"monthly": 0, "yearly": 0},
        "pro": {"monthly": 2900, "yearly": 29000},  # $29/month, $290/year
        "enterprise": {"monthly": 14900, "yearly": 149000},  # $149/month, $1,490/year
    }

    # Feature limits per plan (aligned with frontend plan cards)
    PLAN_LIMITS = {
        "free": {
            "max_shipments": 100,
            "max_users": 5,
            "max_ai_requests": 10,
            "real_time_tracking": False,
        },
        "pro": {
            "max_shipments": 2000,
            "max_users": 25,
            "max_ai_requests": 500,
            "real_time_tracking": True,
        },
        "enterprise": {
            "max_shipments": -1,  # Unlimited
            "max_users": -1,  # Unlimited
            "max_ai_requests": -1,  # Unlimited
            "real_time_tracking": True,
        },
    }

    # Feature sets per plan
    PLAN_FEATURES = {
        "free": [
            "Basic shipment tracking",
            "Community support",
            "Single-user workspace",
            "Basic reporting",
        ],
        "pro": [
            "Advanced shipment tracking",
            "AI route optimization",
            "Real-time tracking",
            "Team collaboration (up to 25 users)",
            "API access",
            "Email support",
            "Advanced reporting & analytics",
        ],
        "enterprise": [
            "Unlimited shipments",
            "Full AI capabilities",
            "Real-time tracking",
            "Unlimited team members",
            "Dedicated API",
            "Priority support",
            "Custom integrations",
            "SLA guarantee",
            "Dedicated account manager",
        ],
    }

    @classmethod
    def plan_price_cents(cls, plan_type: str, billing_cycle: str) -> int:
        """Return Stripe unit_amount in cents for a plan and billing cycle."""
        cycle_key = "yearly" if billing_cycle == "yearly" else "monthly"
        return cls.PLAN_PRICES[plan_type][cycle_key]

    @classmethod
    def plan_price_dollars(cls, plan_type: str, billing_cycle: str) -> float:
        """Return display price in USD dollars."""
        return cls.plan_price_cents(plan_type, billing_cycle) / 100

    async def seed_plans(self, db: AsyncSession) -> None:
        """Seed or sync default billing plans into database."""
        try:
            for plan_key, plan_name in [
                ("free", "Free Plan"),
                ("pro", "Professional Plan"),
                ("enterprise", "Enterprise Plan"),
            ]:
                result = await db.execute(
                    select(BillingPlanModel).where(
                        BillingPlanModel.plan_type == BillingPlan(plan_key)
                    )
                )
                existing = result.scalar_one_or_none()

                prices = self.PLAN_PRICES[plan_key]
                limits = self.PLAN_LIMITS[plan_key]
                features = self.PLAN_FEATURES[plan_key]

                if existing:
                    existing.price_monthly = prices["monthly"] / 100
                    existing.price_yearly = prices["yearly"] / 100
                    existing.max_shipments = limits["max_shipments"]
                    existing.max_users = limits["max_users"]
                    existing.max_ai_requests = limits["max_ai_requests"]
                    existing.features = features
                    logger.info(f"Synced plan pricing/limits: {plan_key}")
                    continue

                plan = BillingPlanModel(
                    name=plan_name,
                    plan_type=BillingPlan(plan_key),
                    price_monthly=prices["monthly"] / 100,
                    price_yearly=prices["yearly"] / 100,
                    max_shipments=limits["max_shipments"],
                    max_users=limits["max_users"],
                    max_ai_requests=limits["max_ai_requests"],
                    features=features,
                    is_active=True,
                )
                db.add(plan)
                logger.info(f"Seeded plan: {plan_name}")

            await db.commit()
            logger.info("Successfully seeded/synced all billing plans")
        except Exception as e:
            await db.rollback()
            logger.error(f"Error seeding plans: {str(e)}")
            raise

    async def create_checkout_session(
        self,
        db: AsyncSession,
        tenant_id: UUID,
        plan_id: UUID,
        billing_cycle: str,
        success_url: str,
        cancel_url: str,
    ) -> CheckoutSessionResponse:
        """
        Create a Stripe checkout session for plan upgrade.

        Args:
            db: Database session
            tenant_id: Tenant ID
            plan_id: Billing plan ID
            billing_cycle: "monthly" or "yearly"
            success_url: URL to redirect on success
            cancel_url: URL to redirect on cancel

        Returns:
            CheckoutSessionResponse with session details

        Raises:
            ValueError: If plan not found or invalid
        """
        try:
            # Get plan details
            result = await db.execute(
                select(BillingPlanModel).where(BillingPlanModel.id == plan_id)
            )
            plan = result.scalar_one_or_none()

            if not plan:
                raise ValueError(f"Plan {plan_id} not found")

            # Get or create Stripe customer
            tenant_result = await db.execute(
                select(Tenant).where(Tenant.id == tenant_id)
            )
            tenant = tenant_result.scalar_one_or_none()
            if not tenant:
                raise ValueError(f"Tenant {tenant_id} not found")

            # Get existing subscription
            sub_result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = sub_result.scalar_one_or_none()

            # Create or get Stripe customer
            stripe_customer_id = None
            if subscription and subscription.stripe_customer_id:
                stripe_customer_id = subscription.stripe_customer_id
            else:
                # Create new customer
                customer = stripe.Customer.create(
                    name=tenant.name,
                    metadata={"tenant_id": str(tenant_id)},
                )
                stripe_customer_id = customer.id

            # Determine price and interval (always from canonical PLAN_PRICES)
            plan_type = plan.plan_type.value
            if billing_cycle == "yearly":
                price_cents = self.plan_price_cents(plan_type, "yearly")
                interval = "year"
            else:
                price_cents = self.plan_price_cents(plan_type, "monthly")
                interval = "month"

            if price_cents == 0:
                # Free plan - don't create checkout, just create subscription directly
                raise ValueError(
                    "Cannot create checkout for free plan. Use direct subscription creation."
                )

            # Create checkout session
            session_sep = "&" if "?" in success_url else "?"
            session = stripe.checkout.Session.create(
                customer=stripe_customer_id,
                payment_method_types=["card"],
                line_items=[
                    {
                        "price_data": {
                            "currency": "usd",
                            "product_data": {
                                "name": plan.name,
                                "description": f"Sham Logistics - {plan.name}",
                                "metadata": {"plan_id": str(plan_id)},
                            },
                            "unit_amount": price_cents,
                            "recurring": {
                                "interval": interval,
                                "interval_count": 1,
                            },
                        },
                        "quantity": 1,
                    }
                ],
                mode="subscription",
                success_url=f"{success_url}{session_sep}session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=cancel_url,
                metadata={
                    "tenant_id": str(tenant_id),
                    "plan_id": str(plan_id),
                    "billing_cycle": billing_cycle,
                },
            )

            logger.info(
                f"Created checkout session {session.id} for tenant {tenant_id}"
            )

            return CheckoutSessionResponse(
                session_id=session.id,
                url=session.url,
                expires_at=datetime.fromtimestamp(
                    session.expires_at, tz=timezone.utc
                ),
            )

        except stripe.error.StripeError as e:
            logger.error(f"Stripe error creating checkout: {str(e)}")
            raise ValueError("Unable to create checkout session.") from e
        except Exception as e:
            logger.error(f"Error creating checkout session: {str(e)}")
            raise

    async def handle_webhook(
        self, db: AsyncSession, payload: bytes, sig_header: str
    ) -> Dict[str, Any]:
        """
        Handle Stripe webhook events.

        Events handled:
        - checkout.session.completed: Activate new subscription
        - invoice.payment_succeeded: Update subscription period
        - invoice.payment_failed: Mark subscription as past_due
        - customer.subscription.deleted: Cancel subscription

        Args:
            db: Database session
            payload: Raw webhook payload
            sig_header: Stripe signature header

        Returns:
            Dictionary with event processing result
        """
        try:
            # Verify webhook signature
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        except ValueError as e:
            logger.error(f"Invalid webhook payload: {str(e)}")
            raise ValueError("Invalid payload")
        except stripe.error.SignatureVerificationError as e:
            logger.error(f"Invalid webhook signature: {str(e)}")
            raise ValueError("Invalid signature")

        event_type = event["type"]
        stripe_event_id = str(event.get("id") or "")
        if not stripe_event_id:
            return {"status": "error", "error": "Stripe event missing id"}

        payload_dict = json.loads(json.dumps(event, default=str))
        claim = StripeWebhookEvent(
            stripe_event_id=stripe_event_id,
            event_type=event_type or "unknown",
            payload=payload_dict,
        )
        db.add(claim)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            logger.info("Duplicate Stripe webhook ignored: %s", stripe_event_id)
            return {"status": "duplicate", "stripe_event_id": stripe_event_id}

        logger.info(f"Processing webhook event: {event_type}")

        result: Dict[str, Any] = {"status": "unhandled"}
        err_msg: Optional[str] = None
        try:
            if event_type == "checkout.session.completed":
                result = await self._handle_checkout_completed(db, event)
            elif event_type == "invoice.payment_succeeded":
                result = await self._handle_payment_succeeded(db, event)
            elif event_type == "invoice.payment_failed":
                result = await self._handle_payment_failed(db, event)
            elif event_type == "customer.subscription.deleted":
                result = await self._handle_subscription_deleted(db, event)
            else:
                logger.info(f"Unhandled event type: {event_type}")
                result = {"status": "unhandled"}
        except Exception as e:
            err_msg = str(e)
            logger.error(f"Error processing webhook: {err_msg}")
            result = {"status": "error", "error": err_msg}

        try:
            rec_r = await db.execute(
                select(StripeWebhookEvent).where(
                    StripeWebhookEvent.stripe_event_id == stripe_event_id
                )
            )
            rec = rec_r.scalar_one_or_none()
            if rec:
                if result.get("status") == "error" or err_msg:
                    rec.processing_error = (err_msg or result.get("error") or "")[:8000]
                else:
                    rec.processed_at = datetime.now(timezone.utc)
            await db.commit()
        except Exception as ex:
            logger.warning("Could not finalize stripe_webhook_events row: %s", ex)

        return result

    async def _handle_checkout_completed(
        self, db: AsyncSession, event: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle checkout.session.completed event."""
        session = event["data"]["object"]
        stripe_subscription_id = session.get("subscription")
        stripe_customer_id = session.get("customer")
        metadata = session.get("metadata", {})

        tenant_id = metadata.get("tenant_id")
        plan_id = metadata.get("plan_id")
        billing_cycle = metadata.get("billing_cycle", "monthly")

        if not tenant_id or not plan_id:
            logger.error(f"Missing metadata in checkout session: {session}")
            return {"status": "error", "error": "Missing metadata"}

        try:
            tenant_id = UUID(tenant_id)
            plan_id = UUID(plan_id)

            # Get plan
            plan_result = await db.execute(
                select(BillingPlanModel).where(BillingPlanModel.id == plan_id)
            )
            plan = plan_result.scalar_one_or_none()
            if not plan:
                raise ValueError(f"Plan {plan_id} not found")

            # Check for existing subscription
            sub_result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = sub_result.scalar_one_or_none()

            # Get Stripe subscription for billing period
            stripe_sub = stripe.Subscription.retrieve(stripe_subscription_id)
            current_period_start = datetime.fromtimestamp(
                stripe_sub.current_period_start, tz=timezone.utc
            )
            current_period_end = datetime.fromtimestamp(
                stripe_sub.current_period_end, tz=timezone.utc
            )

            if subscription:
                # Update existing subscription
                subscription.plan_id = plan_id
                subscription.stripe_subscription_id = stripe_subscription_id
                subscription.stripe_customer_id = stripe_customer_id
                subscription.status = SubscriptionStatus.ACTIVE
                subscription.current_period_start = current_period_start
                subscription.current_period_end = current_period_end
                subscription.monthly_price = (
                    self.PLAN_PRICES[plan.plan_type.value]["monthly"] / 100
                )
                subscription.auto_renew = True
                logger.info(f"Updated subscription for tenant {tenant_id}")
            else:
                # Create new subscription
                subscription = Subscription(
                    tenant_id=tenant_id,
                    plan_id=plan_id,
                    status=SubscriptionStatus.ACTIVE,
                    current_period_start=current_period_start,
                    current_period_end=current_period_end,
                    stripe_subscription_id=stripe_subscription_id,
                    stripe_customer_id=stripe_customer_id,
                    monthly_price=self.PLAN_PRICES[plan.plan_type.value]["monthly"]
                    / 100,
                    auto_renew=True,
                    shipments_used=0,
                    ai_requests_used=0,
                )
                db.add(subscription)
                logger.info(f"Created new subscription for tenant {tenant_id}")

            # Update tenant plan
            tenant_result = await db.execute(
                select(Tenant).where(Tenant.id == tenant_id)
            )
            tenant = tenant_result.scalar_one_or_none()
            if tenant:
                tenant.plan = plan.plan_type
                # Update limits
                limits = self.PLAN_LIMITS[plan.plan_type.value]
                if limits["max_shipments"] > 0:
                    tenant.max_shipments = limits["max_shipments"]
                if limits["max_users"] > 0:
                    tenant.max_users = limits["max_users"]
                tenant.real_time_tracking = limits["real_time_tracking"]

            await db.commit()
            return {"status": "success", "subscription_id": stripe_subscription_id}

        except Exception as e:
            await db.rollback()
            logger.error(f"Error handling checkout completion: {str(e)}")
            return {"status": "error", "error": str(e)}

    async def _handle_payment_succeeded(
        self, db: AsyncSession, event: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle invoice.payment_succeeded event."""
        invoice = event["data"]["object"]
        stripe_subscription_id = invoice.get("subscription")

        if not stripe_subscription_id:
            return {"status": "no_subscription"}

        try:
            # Find subscription
            result = await db.execute(
                select(Subscription).where(
                    Subscription.stripe_subscription_id == stripe_subscription_id
                )
            )
            subscription = result.scalar_one_or_none()

            if not subscription:
                logger.warning(
                    f"Subscription not found for {stripe_subscription_id}"
                )
                return {"status": "subscription_not_found"}

            # Update subscription status and period
            stripe_sub = stripe.Subscription.retrieve(stripe_subscription_id)
            subscription.status = SubscriptionStatus.ACTIVE
            subscription.current_period_start = datetime.fromtimestamp(
                stripe_sub.current_period_start, tz=timezone.utc
            )
            subscription.current_period_end = datetime.fromtimestamp(
                stripe_sub.current_period_end, tz=timezone.utc
            )

            await db.commit()
            logger.info(f"Payment succeeded for subscription {stripe_subscription_id}")
            return {"status": "success"}

        except Exception as e:
            await db.rollback()
            logger.error(f"Error handling payment success: {str(e)}")
            return {"status": "error", "error": str(e)}

    async def _handle_payment_failed(
        self, db: AsyncSession, event: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle invoice.payment_failed event."""
        invoice = event["data"]["object"]
        stripe_subscription_id = invoice.get("subscription")

        if not stripe_subscription_id:
            return {"status": "no_subscription"}

        try:
            # Find subscription
            result = await db.execute(
                select(Subscription).where(
                    Subscription.stripe_subscription_id == stripe_subscription_id
                )
            )
            subscription = result.scalar_one_or_none()

            if not subscription:
                return {"status": "subscription_not_found"}

            # Mark as past due
            subscription.status = SubscriptionStatus.PAST_DUE
            await db.commit()
            logger.warning(
                f"Payment failed for subscription {stripe_subscription_id}, marked past_due"
            )
            return {"status": "success"}

        except Exception as e:
            await db.rollback()
            logger.error(f"Error handling payment failure: {str(e)}")
            return {"status": "error", "error": str(e)}

    async def _handle_subscription_deleted(
        self, db: AsyncSession, event: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Handle customer.subscription.deleted event."""
        subscription_data = event["data"]["object"]
        stripe_subscription_id = subscription_data.get("id")

        try:
            # Find subscription
            result = await db.execute(
                select(Subscription).where(
                    Subscription.stripe_subscription_id == stripe_subscription_id
                )
            )
            subscription = result.scalar_one_or_none()

            if not subscription:
                return {"status": "subscription_not_found"}

            # Mark as cancelled
            subscription.status = SubscriptionStatus.CANCELLED
            subscription.auto_renew = False
            await db.commit()
            logger.info(f"Subscription {stripe_subscription_id} marked as cancelled")
            return {"status": "success"}

        except Exception as e:
            await db.rollback()
            logger.error(f"Error handling subscription deletion: {str(e)}")
            return {"status": "error", "error": str(e)}

    async def get_subscription(
        self, db: AsyncSession, tenant_id: UUID
    ) -> Optional[SubscriptionResponse]:
        """
        Get current subscription for a tenant.

        Args:
            db: Database session
            tenant_id: Tenant ID

        Returns:
            SubscriptionResponse or None if not found
        """
        try:
            result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = result.scalar_one_or_none()

            if subscription:
                return SubscriptionResponse.from_orm(subscription)
            return None

        except Exception as e:
            logger.error(f"Error getting subscription: {str(e)}")
            raise

    async def cancel_subscription(
        self, db: AsyncSession, tenant_id: UUID
    ) -> Dict[str, Any]:
        """
        Cancel a subscription. If it has a Stripe subscription ID, cancel in Stripe too.

        Args:
            db: Database session
            tenant_id: Tenant ID

        Returns:
            Result dictionary
        """
        try:
            result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = result.scalar_one_or_none()

            if not subscription:
                raise ValueError("Subscription not found")

            # Cancel in Stripe if exists
            if subscription.stripe_subscription_id:
                try:
                    stripe.Subscription.delete(subscription.stripe_subscription_id)
                    logger.info(
                        f"Cancelled Stripe subscription {subscription.stripe_subscription_id}"
                    )
                except stripe.error.StripeError as e:
                    logger.error(f"Error cancelling Stripe subscription: {str(e)}")
                    # Continue anyway - update local record

            # Update subscription
            subscription.status = SubscriptionStatus.CANCELLED
            subscription.auto_renew = False
            await db.commit()

            logger.info(f"Cancelled subscription for tenant {tenant_id}")
            return {"status": "success", "subscription_id": str(subscription.id)}

        except Exception as e:
            await db.rollback()
            logger.error(f"Error cancelling subscription: {str(e)}")
            raise

    async def reactivate_subscription(
        self, db: AsyncSession, tenant_id: UUID
    ) -> Dict[str, Any]:
        """
        Reactivate a cancelled subscription.

        Args:
            db: Database session
            tenant_id: Tenant ID

        Returns:
            Result dictionary
        """
        try:
            result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = result.scalar_one_or_none()

            if not subscription:
                raise ValueError("Subscription not found")

            if subscription.status != SubscriptionStatus.CANCELLED:
                raise ValueError(
                    f"Can only reactivate cancelled subscriptions. Current status: {subscription.status}"
                )

            # Reactivate in Stripe if exists
            if subscription.stripe_subscription_id:
                try:
                    stripe_sub = stripe.Subscription.retrieve(
                        subscription.stripe_subscription_id
                    )
                    # Reactivate by setting billing cycle anchor to now
                    stripe_sub = stripe.Subscription.modify(
                        subscription.stripe_subscription_id,
                        pause_collection=None,
                    )
                    logger.info(
                        f"Reactivated Stripe subscription {subscription.stripe_subscription_id}"
                    )
                except stripe.error.StripeError as e:
                    logger.warning(
                        f"Could not reactivate in Stripe: {str(e)}. Updating local only."
                    )

            # Update subscription
            subscription.status = SubscriptionStatus.ACTIVE
            subscription.auto_renew = True
            await db.commit()

            logger.info(f"Reactivated subscription for tenant {tenant_id}")
            return {"status": "success", "subscription_id": str(subscription.id)}

        except Exception as e:
            await db.rollback()
            logger.error(f"Error reactivating subscription: {str(e)}")
            raise

    async def get_usage(
        self, db: AsyncSession, tenant_id: UUID
    ) -> UsageResponse:
        """
        Get current usage metrics for a tenant.

        Args:
            db: Database session
            tenant_id: Tenant ID

        Returns:
            UsageResponse with current usage and limits
        """
        try:
            # Get subscription and plan
            sub_result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = sub_result.scalar_one_or_none()

            if not subscription:
                raise ValueError("Subscription not found")

            # Get plan for limits
            plan_result = await db.execute(
                select(BillingPlanModel).where(
                    BillingPlanModel.id == subscription.plan_id
                )
            )
            plan = plan_result.scalar_one_or_none()

            if not plan:
                raise ValueError("Plan not found")

            # Get usage from subscription
            shipments_used = subscription.shipments_used
            ai_requests_used = subscription.ai_requests_used
            shipments_limit = plan.max_shipments
            ai_requests_limit = plan.max_ai_requests

            # Calculate usage percentage
            if shipments_limit == -1:  # Unlimited
                usage_percentage = 0.0
            else:
                usage_percentage = (
                    (shipments_used / shipments_limit) * 100
                    if shipments_limit > 0
                    else 0.0
                )

            return UsageResponse(
                shipments_used=shipments_used,
                shipments_limit=shipments_limit,
                ai_requests_used=ai_requests_used,
                ai_requests_limit=ai_requests_limit,
                usage_percentage=usage_percentage,
            )

        except Exception as e:
            logger.error(f"Error getting usage: {str(e)}")
            raise

    async def increment_usage(
        self,
        db: AsyncSession,
        tenant_id: UUID,
        usage_type: str,
        amount: int = 1,
    ) -> bool:
        """
        Increment usage counter for a tenant.

        Args:
            db: Database session
            tenant_id: Tenant ID
            usage_type: Type of usage ("shipment" or "ai_request")
            amount: Amount to increment by

        Returns:
            True if within limits, False if limit exceeded
        """
        try:
            # Get subscription and plan
            sub_result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = sub_result.scalar_one_or_none()

            if not subscription:
                raise ValueError("Subscription not found")

            plan_result = await db.execute(
                select(BillingPlanModel).where(
                    BillingPlanModel.id == subscription.plan_id
                )
            )
            plan = plan_result.scalar_one_or_none()

            if not plan:
                raise ValueError("Plan not found")

            # Check limits and increment
            if usage_type == "shipment":
                if (
                    plan.max_shipments != -1
                    and subscription.shipments_used + amount > plan.max_shipments
                ):
                    logger.warning(
                        f"Shipment limit exceeded for tenant {tenant_id}"
                    )
                    return False
                subscription.shipments_used += amount

            elif usage_type == "ai_request":
                if (
                    plan.max_ai_requests != -1
                    and subscription.ai_requests_used + amount
                    > plan.max_ai_requests
                ):
                    logger.warning(
                        f"AI request limit exceeded for tenant {tenant_id}"
                    )
                    return False
                subscription.ai_requests_used += amount
            else:
                raise ValueError(f"Unknown usage type: {usage_type}")

            await db.commit()
            return True

        except Exception as e:
            await db.rollback()
            logger.error(f"Error incrementing usage: {str(e)}")
            raise

    async def check_limit(
        self, db: AsyncSession, tenant_id: UUID, resource: str
    ) -> bool:
        """
        Check if tenant is within their plan limits.

        Args:
            db: Database session
            tenant_id: Tenant ID
            resource: Resource type ("shipment", "users", "ai_request")

        Returns:
            True if within limits, False otherwise
        """
        try:
            # Get subscription
            sub_result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = sub_result.scalar_one_or_none()

            if not subscription:
                raise ValueError("Subscription not found")

            # Get plan
            plan_result = await db.execute(
                select(BillingPlanModel).where(
                    BillingPlanModel.id == subscription.plan_id
                )
            )
            plan = plan_result.scalar_one_or_none()

            if not plan:
                raise ValueError("Plan not found")

            # Check resource limit
            if resource == "shipment":
                if plan.max_shipments == -1:  # Unlimited
                    return True
                return subscription.shipments_used < plan.max_shipments

            elif resource == "ai_request":
                if plan.max_ai_requests == -1:  # Unlimited
                    return True
                return subscription.ai_requests_used < plan.max_ai_requests

            elif resource == "users":
                # Count active users in tenant
                from app.models.user import User

                user_result = await db.execute(
                    select(User).where(
                        and_(User.tenant_id == tenant_id, User.is_active == True)
                    )
                )
                user_count = len(user_result.scalars().all())

                if plan.max_users == -1:  # Unlimited
                    return True
                return user_count < plan.max_users

            else:
                raise ValueError(f"Unknown resource type: {resource}")

        except Exception as e:
            logger.error(f"Error checking limit: {str(e)}")
            raise

    async def reset_monthly_usage(self, db: AsyncSession, tenant_id: UUID) -> None:
        """
        Reset monthly usage counters (called on billing cycle renewal).

        Args:
            db: Database session
            tenant_id: Tenant ID
        """
        try:
            result = await db.execute(
                select(Subscription).where(Subscription.tenant_id == tenant_id)
            )
            subscription = result.scalar_one_or_none()

            if subscription:
                subscription.shipments_used = 0
                subscription.ai_requests_used = 0
                await db.commit()
                logger.info(f"Reset monthly usage for tenant {tenant_id}")

        except Exception as e:
            await db.rollback()
            logger.error(f"Error resetting usage: {str(e)}")
            raise

    async def create_billing_portal_session(
        self,
        db: AsyncSession,
        tenant_id: UUID,
        return_url: str,
    ) -> Dict[str, str]:
        """
        Create a Stripe Billing Portal session for the tenant's subscription.

        Raises:
            StripeNotConfiguredError: STRIPE_SECRET_KEY is missing.
            BillingPortalUnavailableError: No Stripe customer on subscription.
            ValueError: Stripe API failure (safe message only).
        """
        if not (settings.STRIPE_SECRET_KEY or "").strip():
            raise StripeNotConfiguredError("Stripe is not configured.")

        sub_result = await db.execute(
            select(Subscription).where(Subscription.tenant_id == tenant_id)
        )
        subscription = sub_result.scalar_one_or_none()

        stripe_customer_id = (
            subscription.stripe_customer_id.strip()
            if subscription and subscription.stripe_customer_id
            else None
        )
        if not stripe_customer_id:
            raise BillingPortalUnavailableError(
                "Billing portal is not available for this subscription."
            )

        try:
            session = stripe.billing_portal.Session.create(
                customer=stripe_customer_id,
                return_url=return_url,
            )
            logger.info(
                "Created billing portal session for tenant %s", tenant_id
            )
            return {"url": session.url}
        except stripe.error.StripeError as e:
            logger.error(
                "Stripe portal error for tenant %s: %s", tenant_id, str(e)
            )
            raise ValueError("Unable to open billing portal.") from e


# Singleton instance
billing_service = BillingService()

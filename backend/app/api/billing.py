from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from typing import Dict, Any
import logging

from app.core.database import get_db
from app.api.deps import get_current_user, get_tenant_id_from_user, require_role
from app.models.user import User, UserRole
from app.models.billing import BillingPlanModel
from app.schemas.billing import (
    SubscriptionResponse,
    UsageResponse,
    CheckoutSessionRequest,
    CheckoutSessionResponse,
    BillingPortalResponse,
    PlanResponse,
)
from app.services.billing_service import (
    billing_service,
    StripeNotConfiguredError,
    BillingPortalUnavailableError,
)
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()

# Tenant billing management — org administrators only (legacy admin alias included).
_BILLING_MANAGE_ROLES = (
    UserRole.ORG_ADMIN,
    UserRole.ADMIN,
    UserRole.SUPER_ADMIN,
)


def _plan_to_response(plan: BillingPlanModel) -> PlanResponse:
    """Map DB plan row to API response using canonical pricing constants."""
    plan_key = plan.plan_type.value
    prices = billing_service.PLAN_PRICES[plan_key]
    limits = billing_service.PLAN_LIMITS[plan_key]
    features = plan.features or billing_service.PLAN_FEATURES.get(plan_key, [])
    return PlanResponse(
        id=plan.id,
        name=plan.name,
        plan_type=plan.plan_type,
        price_monthly=prices["monthly"] / 100,
        price_yearly=prices["yearly"] / 100,
        max_shipments=limits["max_shipments"],
        max_users=limits["max_users"],
        max_ai_requests=limits["max_ai_requests"],
        features=features if isinstance(features, list) else list(features),
        is_active=plan.is_active,
    )


def _billing_dashboard_url(suffix: str = "") -> str:
    base = settings.PUBLIC_FRONTEND_URL.rstrip("/")
    return f"{base}/dashboard/billing{suffix}"


@router.get("/plans", response_model=list[PlanResponse])
async def list_plans(
    db: AsyncSession = Depends(get_db),
):
    """Get all available billing plans."""
    try:
        result = await db.execute(
            select(BillingPlanModel).where(BillingPlanModel.is_active == True)
        )
        plans = result.scalars().all()

        return [_plan_to_response(plan) for plan in plans]

    except Exception as e:
        logger.error(f"Error listing plans: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error listing plans",
        )


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Get current subscription details for authenticated user's tenant."""
    try:
        subscription = await billing_service.get_subscription(db, tenant_id)

        if subscription is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Subscription not found",
            )

        return subscription

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting subscription: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving subscription",
        )


@router.post("/checkout", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    request: CheckoutSessionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_BILLING_MANAGE_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Create a Stripe checkout session for plan upgrade."""
    try:
        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.id == request.plan_id,
                BillingPlanModel.is_active == True,
            )
        )
        plan = plan_result.scalar_one_or_none()

        if not plan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Plan not found",
            )

        if plan.plan_type.value == "free":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot create checkout for free plan",
            )

        success_url = _billing_dashboard_url("?success=1")
        cancel_url = _billing_dashboard_url("?cancelled=1")

        session = await billing_service.create_checkout_session(
            db,
            tenant_id,
            request.plan_id,
            request.billing_cycle,
            success_url,
            cancel_url,
        )

        return session

    except HTTPException:
        raise
    except ValueError as e:
        logger.warning(f"Validation error creating checkout: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error creating checkout session: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error creating checkout session",
        )


@router.post("/portal", response_model=BillingPortalResponse)
async def create_billing_portal_session(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_BILLING_MANAGE_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Create a Stripe Billing Portal session for the current tenant."""
    try:
        return_url = _billing_dashboard_url()
        result = await billing_service.create_billing_portal_session(
            db, tenant_id, return_url
        )
        return BillingPortalResponse(url=result["url"])

    except StripeNotConfiguredError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe is not configured.",
        )
    except BillingPortalUnavailableError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except ValueError as e:
        logger.warning(f"Portal validation error for tenant {tenant_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error creating billing portal session: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error creating billing portal session",
        )


@router.post("/webhook/stripe", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Handle Stripe webhook events.

    No authentication required - signature verified by Stripe.
    """
    try:
        payload = await request.body()
        sig_header = request.headers.get("stripe-signature")

        if not sig_header:
            logger.warning("Missing stripe-signature header")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing stripe-signature header",
            )

        result = await billing_service.handle_webhook(db, payload, sig_header)

        return {"received": True, "result": result}

    except HTTPException:
        raise
    except ValueError as e:
        logger.warning(f"Webhook validation error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error processing webhook: {str(e)}")
        return {"received": True, "error": str(e)}


@router.get("/usage", response_model=UsageResponse)
async def get_usage_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Get usage metrics for current subscription."""
    try:
        usage = await billing_service.get_usage(db, tenant_id)
        return usage

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error getting usage: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving usage metrics",
        )


@router.post("/cancel")
async def cancel_subscription(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_BILLING_MANAGE_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
) -> Dict[str, Any]:
    """Cancel current subscription."""
    try:
        result = await billing_service.cancel_subscription(db, tenant_id)
        return result

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error cancelling subscription: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error cancelling subscription",
        )


@router.post("/reactivate")
async def reactivate_subscription(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_BILLING_MANAGE_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
) -> Dict[str, Any]:
    """Reactivate a cancelled subscription."""
    try:
        result = await billing_service.reactivate_subscription(db, tenant_id)
        return result

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error reactivating subscription: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error reactivating subscription",
        )

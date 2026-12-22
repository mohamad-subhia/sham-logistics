from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
from app.models.tenant import BillingPlan
from app.models.billing import SubscriptionStatus


class PlanResponse(BaseModel):
    """Billing plan response schema."""
    id: UUID
    name: str
    plan_type: BillingPlan
    price_monthly: float = Field(ge=0)
    price_yearly: float = Field(ge=0)
    max_shipments: int = Field(ge=-1)
    max_users: int = Field(ge=-1)
    max_ai_requests: int = Field(ge=-1)
    features: List[str]
    is_active: bool

    class Config:
        from_attributes = True


class SubscriptionBase(BaseModel):
    """Base subscription schema."""
    plan_id: UUID
    status: SubscriptionStatus


class SubscriptionCreate(BaseModel):
    """Subscription creation schema."""
    tenant_id: UUID
    plan_id: UUID
    stripe_subscription_id: Optional[str] = Field(None, max_length=255)


class SubscriptionUpdate(BaseModel):
    """Subscription update schema."""
    plan_id: Optional[UUID] = None
    status: Optional[SubscriptionStatus] = None
    auto_renew: Optional[bool] = None


class SubscriptionResponse(SubscriptionBase):
    """Subscription response schema."""
    id: UUID
    tenant_id: UUID
    current_period_start: datetime
    current_period_end: datetime
    monthly_price: float
    auto_renew: bool
    shipments_used: int = Field(ge=0)
    ai_requests_used: int = Field(ge=0)
    stripe_subscription_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UsageResponse(BaseModel):
    """Usage metrics schema."""
    shipments_used: int = Field(ge=0)
    shipments_limit: int = Field(ge=-1)
    ai_requests_used: int = Field(ge=0)
    ai_requests_limit: int = Field(ge=-1)
    usage_percentage: float = Field(ge=0, le=100)


class UsageMetrics(BaseModel):
    """Usage metrics for current subscription."""
    shipments_count: int = Field(ge=0)
    ai_requests_count: int = Field(ge=0)
    shipments_limit: int = Field(ge=-1)
    ai_requests_limit: int = Field(ge=-1)
    usage_percentage: float = Field(ge=0, le=100)


class BillingEventCreate(BaseModel):
    """Billing event creation schema."""
    tenant_id: UUID
    event_type: str = Field(..., max_length=100)
    shipment_id: Optional[UUID] = None
    quantity: float = Field(default=1.0, ge=0)
    unit: str = Field(..., max_length=50)
    price_per_unit: float = Field(..., ge=0)
    total_price: float = Field(..., ge=0)
    description: Optional[str] = Field(None, max_length=500)

    @field_validator("total_price")
    @classmethod
    def validate_total_price(cls, v: float, info) -> float:
        """Validate total price calculation."""
        if "quantity" in info.data and "price_per_unit" in info.data:
            expected = info.data["quantity"] * info.data["price_per_unit"]
            if abs(v - expected) > 0.01:  # Allow for floating point rounding
                raise ValueError(f"Total price should be quantity * price_per_unit ({expected})")
        return v


class BillingEventResponse(BaseModel):
    """Billing event response schema."""
    id: UUID
    tenant_id: UUID
    event_type: str
    shipment_id: Optional[UUID] = None
    quantity: float
    unit: str
    price_per_unit: float
    total_price: float
    description: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CheckoutSessionRequest(BaseModel):
    """Stripe checkout session request."""
    plan_id: UUID
    billing_cycle: str = Field(default="monthly", pattern="^(monthly|yearly)$")


class CheckoutSessionResponse(BaseModel):
    """Stripe checkout session response."""
    session_id: str
    url: str
    expires_at: datetime


class BillingPortalResponse(BaseModel):
    """Stripe billing portal session response."""
    url: str


class UpgradeRequest(BaseModel):
    """Plan upgrade request schema."""
    plan_id: UUID
    auto_renew: bool = Field(default=True)

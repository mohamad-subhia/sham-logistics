from sqlalchemy import Column, String, Float, Boolean, Text, ForeignKey, Integer, DateTime
from sqlalchemy.dialects.postgresql import UUID, JSON
from sqlalchemy.orm import relationship
import enum

from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum
from app.models.tenant import BillingPlan


class SubscriptionStatus(str, enum.Enum):
    """Subscription status enumeration."""
    ACTIVE = "active"
    CANCELLED = "cancelled"
    PAST_DUE = "past_due"
    EXPIRED = "expired"
    TRIALING = "trialing"


class BillingPlanModel(BaseModel):
    """Billing plan model for storing plan definitions."""
    __tablename__ = "billing_plans"

    name = Column(String(50), unique=True, nullable=False, index=True)
    code = Column(String(64), nullable=True, unique=True, index=True)
    description = Column(Text, nullable=True)
    plan_type = Column(
        lowercase_pg_enum(BillingPlan, "billingplan"),
        nullable=False,
        unique=True,
        index=True,
    )
    price_monthly = Column(Float, nullable=False)
    price_yearly = Column(Float, nullable=False)

    # Limits
    max_shipments = Column(Integer, nullable=False)
    max_users = Column(Integer, nullable=False)
    max_ai_requests = Column(Integer, nullable=False)

    # Features
    features = Column(JSON, default=dict, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    ai_enabled = Column(Boolean, default=False, nullable=False)
    realtime_tracking_enabled = Column(Boolean, default=False, nullable=False)

    # Relationships
    subscriptions = relationship("Subscription", back_populates="plan")

    def __repr__(self) -> str:
        return f"<BillingPlanModel name={self.name} price_monthly={self.price_monthly}>"


class Subscription(BaseModel):
    """Subscription model for billing and plan management."""
    __tablename__ = "subscriptions"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True, unique=True)
    plan_id = Column(UUID(as_uuid=True), ForeignKey("billing_plans.id", ondelete="RESTRICT"), nullable=False, index=True)
    status = Column(
        lowercase_pg_enum(SubscriptionStatus, "subscriptionstatus"),
        default=SubscriptionStatus.ACTIVE,
        nullable=False,
        index=True,
    )

    # Billing dates
    current_period_start = Column(DateTime(timezone=True), nullable=False)
    current_period_end = Column(DateTime(timezone=True), nullable=False)

    # Stripe integration
    stripe_subscription_id = Column(String(255), nullable=True, unique=True, index=True)
    stripe_customer_id = Column(String(255), nullable=True, index=True)

    # Pricing
    monthly_price = Column(Float, nullable=False)
    auto_renew = Column(Boolean, default=True, nullable=False)

    # Usage tracking
    shipments_used = Column(Integer, default=0, nullable=False)
    ai_requests_used = Column(Integer, default=0, nullable=False)
    user_usage = Column(Integer, default=0, nullable=False)
    shipment_usage = Column(Integer, default=0, nullable=False)

    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    tenant = relationship("Tenant", back_populates="subscriptions")
    plan = relationship("BillingPlanModel", back_populates="subscriptions")

    def __repr__(self) -> str:
        return f"<Subscription id={self.id} tenant={self.tenant_id} plan_id={self.plan_id}>"


class BillingEvent(BaseModel):
    """Billing event model for usage tracking and metering."""
    __tablename__ = "billing_events"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(100), nullable=False, index=True)  # e.g., "shipment_created", "ai_prediction"
    shipment_id = Column(UUID(as_uuid=True), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True)

    # Metering
    quantity = Column(Float, default=1.0, nullable=False)
    unit = Column(String(50), nullable=False)  # e.g., "shipment", "prediction", "api_call"
    price_per_unit = Column(Float, nullable=False)
    total_price = Column(Float, nullable=False)

    # Metadata ("metadata" is reserved by SQLAlchemy declarative; use event_metadata on the
    # Python side and keep the DB column named "metadata" for backwards compatibility).
    description = Column(Text, nullable=True)
    event_metadata = Column("metadata", JSON, nullable=True)

    # Relationships
    tenant = relationship("Tenant", back_populates="billing_events")

    def __repr__(self) -> str:
        return f"<BillingEvent id={self.id} tenant={self.tenant_id} type={self.event_type}>"

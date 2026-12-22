from sqlalchemy import Column, String, Boolean, Integer, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSON
import enum
from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum


class BillingPlan(str, enum.Enum):
    """Billing plan enumeration."""
    FREE = "free"
    STARTER = "starter"
    PRO = "pro"
    BUSINESS = "business"
    ENTERPRISE = "enterprise"


class Tenant(BaseModel):
    """Tenant model for multi-tenant support."""
    __tablename__ = "tenants"

    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, nullable=False, index=True)
    plan = Column(
        lowercase_pg_enum(BillingPlan, "billingplan"),
        default=BillingPlan.FREE,
        nullable=False,
        index=True,
    )
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    logo_url = Column(String(500), nullable=True)
    website = Column(String(500), nullable=True)

    # Settings and limits
    max_shipments = Column(Integer, default=100, nullable=False)
    max_users = Column(Integer, default=5, nullable=False)
    ai_enabled = Column(Boolean, default=True, nullable=False)
    real_time_tracking = Column(Boolean, default=True, nullable=False)

    # Feature flags
    features = Column(JSON, default=dict, nullable=False)  # JSON object for flexible feature flags

    deleted_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    warehouses = relationship("Warehouse", back_populates="tenant", cascade="all, delete-orphan")
    shipments = relationship("Shipment", back_populates="tenant", cascade="all, delete-orphan")
    subscriptions = relationship("Subscription", back_populates="tenant", cascade="all, delete-orphan")
    tracking_events = relationship("TrackingEvent", back_populates="tenant", cascade="all, delete-orphan")
    billing_events = relationship("BillingEvent", back_populates="tenant", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="tenant", cascade="all, delete-orphan")
    shipment_status_history_entries = relationship(
        "ShipmentStatusHistory",
        back_populates="tenant",
        cascade="all, delete-orphan",
    )
    audit_logs = relationship("AuditLog", back_populates="tenant")
    shipment_change_logs = relationship(
        "ShipmentChangeLog",
        back_populates="tenant",
        cascade="all, delete-orphan",
    )
    entity_activity_logs = relationship(
        "EntityActivityLog",
        back_populates="tenant",
        cascade="all, delete-orphan",
    )
    stripe_webhook_events = relationship(
        "StripeWebhookEvent",
        back_populates="tenant",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<Tenant id={self.id} name={self.name} plan={self.plan}>"

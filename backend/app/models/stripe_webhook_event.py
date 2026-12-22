"""Stripe webhook idempotency + payload storage (not exposed on normal APIs)."""

from sqlalchemy import Column, String, Text, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.models.base import BaseModel


class StripeWebhookEvent(BaseModel):
    __tablename__ = "stripe_webhook_events"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    stripe_event_id = Column(String(255), nullable=False, unique=True, index=True)
    event_type = Column(String(120), nullable=False, index=True)
    payload = Column(JSONB, nullable=False)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    processing_error = Column(Text, nullable=True)

    tenant = relationship("Tenant", back_populates="stripe_webhook_events")

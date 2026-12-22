from sqlalchemy import Column, String, ForeignKey, DateTime, Float
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from app.models.base import BaseModel


class AIAnalysis(BaseModel):
    __tablename__ = "ai_analyses"

    tenant_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    shipment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    analysis_type = Column(String(64), nullable=False, index=True, default="shipment_risk")
    provider = Column(String(64), nullable=False, index=True, default="local")
    model_name = Column(String(128), nullable=True)
    risk_score = Column(Float, nullable=False, default=0.0)
    delay_probability = Column(Float, nullable=False, default=0.0)
    anomaly_score = Column(Float, nullable=False, default=0.0)
    confidence_score = Column(Float, nullable=False, default=0.0)
    explanation = Column(String(2000), nullable=True)
    input_payload = Column(JSONB, nullable=True)
    factors = Column(JSONB, nullable=True)
    output_payload = Column(JSONB, nullable=True)
    analyzed_at = Column(DateTime(timezone=True), nullable=True)
    cost_usd = Column(Float, nullable=False, default=0.0)

    shipment = relationship("Shipment", foreign_keys=[shipment_id])

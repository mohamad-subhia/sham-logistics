from pydantic import BaseModel, Field
from typing import Any


class AIAnalysisResponse(BaseModel):
    id: str
    shipment_id: str
    analysis_type: str
    provider: str
    model_name: str | None = None
    risk_score: float = Field(ge=0, le=1)
    delay_probability: float = Field(ge=0, le=1)
    anomaly_score: float = Field(ge=0, le=1)
    confidence_score: float = Field(ge=0, le=1)
    explanation: str | None = None
    factors: list[dict[str, Any]] = Field(default_factory=list)
    analyzed_at: str | None = None


class AIAnalysisListResponse(BaseModel):
    items: list[AIAnalysisResponse]
    total: int


class AICostBreakdown(BaseModel):
    provider: str
    total_cost_usd: float
    analyses: int


class AICostSummaryResponse(BaseModel):
    total_cost_usd: float
    total_analyses: int
    breakdown: list[AICostBreakdown]


class AICostTrendPoint(BaseModel):
    bucket: str
    total_cost_usd: float
    analyses: int


class AICostTrendResponse(BaseModel):
    period_days: int
    bucket: str
    points: list[AICostTrendPoint]

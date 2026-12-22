"""Parse and validate LLM JSON responses into typed IntelligenceResult objects."""

from __future__ import annotations

import json
from pydantic import BaseModel, Field, ValidationError

from app.ai.types import IntelligenceResult


class AIResponseSchema(BaseModel):
    """Pydantic schema for required risk fields returned by all providers."""

    risk_score: float = Field(ge=0, le=1)
    delay_probability: float = Field(ge=0, le=1)
    anomaly_score: float = Field(ge=0, le=1)
    confidence_score: float = Field(ge=0, le=1)
    explanation: str = ""
    factors: list[dict] = Field(default_factory=list)


def extract_json_object(text: str) -> dict:
    """Strip markdown fences and extract the first JSON object from free-form LLM text."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:].strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start >= 0 and end > start:
            return json.loads(stripped[start : end + 1])
        raise


def parse_ai_result(
    *,
    provider: str,
    model: str,
    text: str,
    output_payload: dict | None = None,
) -> IntelligenceResult:
    """Validate parsed JSON and build IntelligenceResult for persistence and WebSocket events."""
    parsed = extract_json_object(text)
    obj = AIResponseSchema.model_validate(parsed)
    return IntelligenceResult(
        provider=provider,
        model=model,
        risk_score=float(obj.risk_score),
        delay_probability=float(obj.delay_probability),
        anomaly_score=float(obj.anomaly_score),
        confidence_score=float(obj.confidence_score),
        explanation=obj.explanation,
        factors=obj.factors,
        output_payload=output_payload or parsed,
        cost_usd=0.0,
    )

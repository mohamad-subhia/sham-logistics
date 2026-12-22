"""Service layer — runs intelligence pipeline, caches results, persists to DB."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_analysis import AIAnalysis
from app.ai.types import IntelligenceInput, IntelligenceResult
from app.ai.pipelines.shipment_intelligence_pipeline import ShipmentIntelligencePipeline
from app.ai.services.cost_policy import tenant_cost_policy
from app.core.cache_service import cache_service


class AIIntelligenceService:
    """Entry point for shipment risk analysis with tenant budget enforcement."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.pipeline = ShipmentIntelligencePipeline()

    async def analyze_only(self, payload: IntelligenceInput) -> IntelligenceResult:
        """Run pipeline without DB write (preview / command-center live refresh)."""
        if not await tenant_cost_policy.remaining_ai_budget_ok(payload.tenant_id):
            # Over budget → force free local heuristic scorer only.
            payload.context["force_local_only"] = True
        return await self.pipeline.run(payload)

    async def analyze_and_persist(self, payload: IntelligenceInput) -> IntelligenceResult:
        """Cache-aware analysis; stores AIAnalysis row and tracks external API cost."""
        cache_key = cache_service.tenant_key(
            payload.tenant_id,
            "ai",
            "shipment-risk",
            payload.shipment_id,
        )
        cached = await cache_service.get(cache_key)
        if cached:
            return IntelligenceResult(**cached)

        if not await tenant_cost_policy.remaining_ai_budget_ok(payload.tenant_id):
            payload.context["force_local_only"] = True

        result = await self.pipeline.run(payload)
        row = AIAnalysis(
            id=uuid4(),
            tenant_id=UUID(payload.tenant_id),
            shipment_id=UUID(payload.shipment_id),
            analysis_type="shipment_risk",
            provider=result.provider,
            model_name=result.model,
            risk_score=result.risk_score,
            delay_probability=result.delay_probability,
            anomaly_score=result.anomaly_score,
            confidence_score=result.confidence_score,
            explanation=result.explanation,
            input_payload=payload.context,
            factors=result.factors,
            output_payload=result.output_payload,
            analyzed_at=datetime.now(timezone.utc),
            cost_usd=result.cost_usd,
        )
        self.db.add(row)
        await self.db.flush()
        await cache_service.set(cache_key, result.__dict__, ttl_seconds=300)
        await tenant_cost_policy.consume_external_cost(payload.tenant_id, float(result.cost_usd or 0.0))
        return result

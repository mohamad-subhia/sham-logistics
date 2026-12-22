"""Zero-cost local provider — delegates to weighted risk_engine scorer."""

from __future__ import annotations

from app.ai.providers.base import AIProvider
from app.ai.types import IntelligenceInput, IntelligenceResult
from app.ai.scoring.risk_engine import compute_local_intelligence


class LocalProvider(AIProvider):
    """Always-available fallback; no external API or LLM cost."""

    name = "local"
    model = "weighted-logistics-v1"

    async def analyze(self, data: IntelligenceInput) -> IntelligenceResult | None:
        return compute_local_intelligence(data)

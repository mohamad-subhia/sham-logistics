"""OpenAI chat-completions adapter for shipment intelligence analysis."""

from __future__ import annotations

import json
import os
import httpx

from app.core.config import settings
from app.ai.providers.costing import estimate_cost_usd
from app.ai.providers.base import AIProvider
from app.ai.providers.parsing import parse_ai_result
from app.ai.types import IntelligenceInput, IntelligenceResult


class OpenAIProvider(AIProvider):
    """Calls OpenAI with structured JSON prompt and maps usage to cost."""

    name = "openai"
    model = settings.OPENAI_MODEL

    async def analyze(self, data: IntelligenceInput) -> IntelligenceResult | None:
        """Run logistics risk analysis via OpenAI; returns None when API key is missing."""
        api_key = settings.OPENAI_API_KEY.strip()
        if not api_key:
            return None
        prompt = (
            "You are a logistics risk model. Return strict JSON with keys "
            "risk_score, delay_probability, anomaly_score, confidence_score, explanation, factors."
        )
        request_payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(data.__dict__)},
            ],
            "temperature": 0.1,
        }
        async with httpx.AsyncClient(timeout=settings.AI_ANALYSIS_TIMEOUT_SECONDS) as client:
            r = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=request_payload,
            )
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"]
        usage = r.json().get("usage", {})
        input_tokens = int(usage.get("prompt_tokens", 0) or 0)
        output_tokens = int(usage.get("completion_tokens", 0) or 0)
        result = parse_ai_result(
            provider=self.name,
            model=self.model,
            text=text,
            output_payload={
                "provider_raw": r.json(),
                "request_payload": request_payload,
                "usage": {
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                },
            },
        )
        result.cost_usd = estimate_cost_usd(self.name, input_tokens, output_tokens)
        return result

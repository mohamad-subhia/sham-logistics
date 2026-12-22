"""Anthropic Messages API adapter for shipment intelligence analysis."""

from __future__ import annotations

import json
import httpx

from app.core.config import settings
from app.ai.providers.base import AIProvider
from app.ai.providers.costing import estimate_cost_usd
from app.ai.providers.parsing import parse_ai_result
from app.ai.types import IntelligenceInput, IntelligenceResult


class AnthropicProvider(AIProvider):
    """Calls Claude with system prompt and aggregates text blocks into a parsed result."""

    name = "anthropic"
    model = settings.ANTHROPIC_MODEL

    async def analyze(self, data: IntelligenceInput) -> IntelligenceResult | None:
        """Run logistics risk analysis via Anthropic; returns None when API key is missing."""
        api_key = settings.ANTHROPIC_API_KEY.strip()
        if not api_key:
            return None
        prompt = (
            "Return strict JSON only with keys: "
            "risk_score, delay_probability, anomaly_score, confidence_score, explanation, factors."
        )
        request_payload = {
            "model": self.model,
            "max_tokens": 500,
            "temperature": 0.1,
            "system": prompt,
            "messages": [{"role": "user", "content": json.dumps(data.__dict__)}],
        }
        async with httpx.AsyncClient(timeout=settings.AI_ANALYSIS_TIMEOUT_SECONDS) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=request_payload,
            )
            response.raise_for_status()
            body = response.json()
            text = ""
            for chunk in body.get("content", []):
                if chunk.get("type") == "text":
                    text += chunk.get("text", "")
        usage = body.get("usage", {})
        input_tokens = int(usage.get("input_tokens", 0) or 0)
        output_tokens = int(usage.get("output_tokens", 0) or 0)
        result = parse_ai_result(
            provider=self.name,
            model=self.model,
            text=text,
            output_payload={
                "provider_raw": body,
                "request_payload": request_payload,
                "usage": {
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                },
            },
        )
        result.cost_usd = estimate_cost_usd(self.name, input_tokens, output_tokens)
        return result

"""Google Gemini generateContent adapter for shipment intelligence analysis."""

from __future__ import annotations

import json
import httpx

from app.core.config import settings
from app.ai.providers.base import AIProvider
from app.ai.providers.costing import estimate_cost_usd
from app.ai.providers.parsing import parse_ai_result
from app.ai.types import IntelligenceInput, IntelligenceResult


class GeminiProvider(AIProvider):
    """Calls Gemini REST API and extracts candidate text for unified parsing."""

    name = "gemini"
    model = settings.GEMINI_MODEL

    async def analyze(self, data: IntelligenceInput) -> IntelligenceResult | None:
        """Run logistics risk analysis via Gemini; returns None when API key is missing."""
        api_key = settings.GEMINI_API_KEY.strip()
        if not api_key:
            return None
        request_payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": (
                                "Return strict JSON only with keys: "
                                "risk_score, delay_probability, anomaly_score, "
                                "confidence_score, explanation, factors. Input: "
                                + json.dumps(data.__dict__)
                            )
                        }
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.1},
        }
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={api_key}"
        )
        async with httpx.AsyncClient(timeout=settings.AI_ANALYSIS_TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=request_payload)
            response.raise_for_status()
            body = response.json()
            text = (
                body.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
        usage = body.get("usageMetadata", {})
        input_tokens = int(usage.get("promptTokenCount", 0) or 0)
        output_tokens = int(usage.get("candidatesTokenCount", 0) or 0)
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

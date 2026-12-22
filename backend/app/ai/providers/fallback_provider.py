"""Multi-provider fallback chain — tries cloud LLMs then local heuristic scorer."""

from __future__ import annotations

import logging

from app.core.config import settings
from app.ai.types import IntelligenceInput, IntelligenceResult
from app.ai.providers.openai_provider import OpenAIProvider
from app.ai.providers.anthropic_provider import AnthropicProvider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.local_provider import LocalProvider

logger = logging.getLogger(__name__)


class ProviderChain:
    """Selects provider order by task criticality and retries on transient failures."""

    def __init__(self) -> None:
        self._providers = {
            "openai": OpenAIProvider(),
            "anthropic": AnthropicProvider(),
            "gemini": GeminiProvider(),
            "local": LocalProvider(),
        }

    async def analyze(self, data: IntelligenceInput) -> IntelligenceResult:
        """Walk provider list until one succeeds; always ends on local if all fail."""
        if data.context.get("force_local_only"):
            order = ["local"]
        elif data.context.get("task_critical"):
            order = [p.strip().lower() for p in settings.AI_PROVIDER_ORDER.split(",") if p.strip()]
        elif data.context.get("medium_reasoning"):
            order = [p for p in [settings.AI_DEFAULT_PROVIDER, "local"] if p]
        else:
            order = ["local"]
        if not order:
            order = [settings.AI_DEFAULT_PROVIDER]

        for name in order:
            provider = self._providers.get(name)
            if provider is None:
                continue
            for attempt in (1, 2):
                try:
                    result = await provider.analyze(data)
                    if result is not None:
                        return result
                    break
                except Exception as exc:
                    logger.warning(
                        "AI provider failed provider=%s attempt=%s err=%s",
                        name,
                        attempt,
                        exc,
                    )
                    if attempt == 2:
                        break

        return await self._providers["local"].analyze(data)  # type: ignore[return-value]

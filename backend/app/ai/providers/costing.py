"""Token-based USD cost estimates per LLM provider for budget tracking and billing."""

from __future__ import annotations

from app.core.config import settings


def estimate_cost_usd(provider: str, input_tokens: int, output_tokens: int) -> float:
    """Compute call cost from configured per-1K input/output rates; unknown providers return 0."""
    provider_key = (provider or "").lower()
    if provider_key == "openai":
        in_rate = settings.OPENAI_INPUT_COST_PER_1K
        out_rate = settings.OPENAI_OUTPUT_COST_PER_1K
    elif provider_key == "anthropic":
        in_rate = settings.ANTHROPIC_INPUT_COST_PER_1K
        out_rate = settings.ANTHROPIC_OUTPUT_COST_PER_1K
    elif provider_key == "gemini":
        in_rate = settings.GEMINI_INPUT_COST_PER_1K
        out_rate = settings.GEMINI_OUTPUT_COST_PER_1K
    else:
        return 0.0
    cost = (max(input_tokens, 0) / 1000.0) * in_rate + (max(output_tokens, 0) / 1000.0) * out_rate
    return round(float(cost), 8)

"""Abstract AI provider contract for shipment intelligence analyzers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from app.ai.types import IntelligenceInput, IntelligenceResult


class AIProvider(ABC):
    """Base class — each provider implements analyze() returning scores or None."""

    name: str = "base"
    model: str = "unknown"

    @abstractmethod
    async def analyze(self, data: IntelligenceInput) -> IntelligenceResult | None:
        """Score shipment; return None to signal skip/failure to ProviderChain."""
        raise NotImplementedError

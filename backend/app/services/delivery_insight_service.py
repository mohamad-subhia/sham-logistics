"""Customer-safe delivery insights for public tracking (no internal IDs, costs, or ops details)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional, Set
from uuid import UUID

from app.models.ai_analysis import AIAnalysis
from app.models.shipment import Shipment
from app.schemas.public_tracking import PublicDeliveryInsight

# Max time delta (ms) to attach an AI analysis row to a tracking event.
MATCH_WINDOW_MS = 20 * 60 * 1000
_MAX_SUMMARY_LEN = 320


def risk_level_from_score(score: float) -> str:
    """Map numeric risk score to low/medium/high labels for public UI."""
    if score >= 0.66:
        return "high"
    if score >= 0.33:
        return "medium"
    return "low"


# Factor names safe to show on customer-facing tracking pages.
_CUSTOMER_SAFE_FACTOR_NAMES = frozenset(
    {
        "weather",
        "adverse_weather",
        "heavy_traffic",
        "traffic",
        "peak_hours",
    }
)


def _is_customer_safe_factor(name: str) -> bool:
    """Filter out internal/driver/warehouse factors from public insight payloads."""
    key = name.strip().lower()
    if key in _CUSTOMER_SAFE_FACTOR_NAMES:
        return True
    if key in {
        "route_duration",
        "driver_reliability",
        "delay_history",
        "customer_sla",
        "night_driving",
        "high_risk_zones",
        "route_deviation",
        "warehouse_congestion",
        "border_crossing",
        "geopolitical_risk",
        "theft_risk",
        "long_distance",
        "distance",
        "urgent_shipment",
        "urgent",
    }:
        return False
    return not any(
        token in key
        for token in (
            "driver",
            "warehouse",
            "border",
            "sla",
            "deviation",
            "reliability",
            "theft",
            "geopolitical",
            "anomaly",
            "duration",
            "risk_zone",
        )
    )


def _sanitize_factors(raw: Any) -> list[dict[str, Any]]:
    """Keep only customer-safe factor dicts with truncated descriptions."""
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for item in raw[:12]:
        if not isinstance(item, dict):
            continue
        name = item.get("name") or item.get("factor") or item.get("key")
        if not name or not _is_customer_safe_factor(str(name)):
            continue
        cleaned: dict[str, Any] = {"name": str(name)}
        if item.get("impact") is not None:
            cleaned["impact"] = item.get("impact")
        if item.get("weight") is not None:
            cleaned["weight"] = item.get("weight")
        if item.get("description"):
            cleaned["description"] = str(item["description"])[:240]
        out.append(cleaned)
    return out


def _sanitize_summary(text: Optional[str]) -> Optional[str]:
    """Normalize whitespace and cap explanation length for public responses."""
    if not text:
        return None
    s = " ".join(str(text).split())
    if len(s) > _MAX_SUMMARY_LEN:
        s = s[: _MAX_SUMMARY_LEN - 1].rstrip() + "…"
    return s


def build_insight_from_shipment(shipment: Shipment) -> Optional[PublicDeliveryInsight]:
    """Build current delivery insight from denormalized shipment AI fields (no DB join)."""
    risk = float(shipment.ai_risk_score or 0)
    delay = float(shipment.ai_delay_probability or 0)
    factors = _sanitize_factors(shipment.ai_risk_factors)
    if risk <= 0 and delay <= 0 and not factors:
        return None
    return PublicDeliveryInsight(
        delay_probability=max(0.0, min(1.0, delay)),
        risk_level=risk_level_from_score(risk),
        summary=None,
        factors=factors,
    )


def build_insight_from_analysis(analysis: AIAnalysis) -> PublicDeliveryInsight:
    """Build insight from a stored AIAnalysis row (includes sanitized explanation)."""
    risk = float(analysis.risk_score or 0)
    delay = float(analysis.delay_probability or 0)
    return PublicDeliveryInsight(
        delay_probability=max(0.0, min(1.0, delay)),
        risk_level=risk_level_from_score(risk),
        summary=_sanitize_summary(analysis.explanation),
        factors=_sanitize_factors(analysis.factors),
    )


def _parse_ms(iso: Optional[str]) -> Optional[int]:
    """Parse ISO timestamp to epoch milliseconds for event–analysis matching."""
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return int(dt.timestamp() * 1000)
    except (TypeError, ValueError):
        return None


def match_analysis_to_event_ms(
    event_ms: int,
    analyses: list[AIAnalysis],
    used_ids: Set[UUID],
) -> Optional[AIAnalysis]:
    """Pick the closest unused analysis within MATCH_WINDOW_MS for a tracking event timestamp."""
    best: Optional[AIAnalysis] = None
    best_delta = MATCH_WINDOW_MS + 1
    for analysis in analyses:
        if analysis.id in used_ids:
            continue
        a_ms = None
        if analysis.analyzed_at:
            a_ms = int(analysis.analyzed_at.timestamp() * 1000)
        elif analysis.created_at:
            a_ms = int(analysis.created_at.timestamp() * 1000)
        if a_ms is None:
            continue
        delta = abs(a_ms - event_ms)
        if delta <= MATCH_WINDOW_MS and delta < best_delta:
            best = analysis
            best_delta = delta
    return best

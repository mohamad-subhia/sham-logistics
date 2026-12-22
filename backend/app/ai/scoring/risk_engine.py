"""Local (zero-cost) weighted risk scorer — used when LLM providers are skipped."""

from __future__ import annotations

from app.ai.types import IntelligenceInput, IntelligenceResult


def clamp(v: float, low: float = 0.0, high: float = 1.0) -> float:
    """Bound numeric scores to [0,1]."""
    return max(low, min(high, float(v)))


def compute_local_intelligence(data: IntelligenceInput) -> IntelligenceResult:
    """Weighted blend of traffic, weather, SLA, driver, and route signals → scores."""
    shipment_priority = float(data.context.get("shipment_priority", 0.0))
    shipment_type_risk = float(data.context.get("shipment_type_risk", 0.0))
    route_duration_risk = float(data.context.get("route_duration_risk", 0.0))
    driver_reliability_risk = float(data.context.get("driver_reliability_risk", data.driver_risk))
    delay_history_risk = float(data.context.get("delay_history_risk", 0.0))
    customer_sla_risk = float(data.context.get("customer_sla_risk", 0.0))
    night_driving_risk = float(data.context.get("night_driving_risk", 0.0))
    high_risk_zone_score = float(data.context.get("high_risk_zone_score", data.geopolitical_risk))
    border_crossing_risk = float(data.context.get("border_crossing_risk", data.border_congestion))

    risk_score = clamp(
        (data.traffic_level * 0.17)
        + (data.weather_score * 0.13)
        + (shipment_priority * 0.05)
        + (shipment_type_risk * 0.08)
        + (border_crossing_risk * 0.08)
        + (route_duration_risk * 0.10)
        + (driver_reliability_risk * 0.10)
        + (delay_history_risk * 0.08)
        + (customer_sla_risk * 0.05)
        + (night_driving_risk * 0.07)
        + (high_risk_zone_score * 0.09),
    )
    delay_probability = clamp(
        (data.traffic_level * 0.22)
        + (data.weather_score * 0.14)
        + (route_duration_risk * 0.12)
        + (border_crossing_risk * 0.12)
        + (delay_history_risk * 0.10)
        + (night_driving_risk * 0.08)
        + (data.route_deviation * 0.12)
        + (driver_reliability_risk * 0.10),
    )
    anomaly_score = clamp((data.route_deviation * 0.6) + (data.driver_risk * 0.4))
    confidence_score = clamp(0.55 + (0.45 * (1.0 - abs(risk_score - delay_probability))))

    factors = [
        {"name": "traffic", "impact": round(data.traffic_level, 4), "source": "traffic_api"},
        {"name": "weather", "impact": round(data.weather_score, 4), "source": "weather_api"},
        {"name": "shipment_priority", "impact": round(shipment_priority, 4), "source": "shipment"},
        {"name": "shipment_type", "impact": round(shipment_type_risk, 4), "source": "shipment"},
        {"name": "border_congestion", "impact": round(border_crossing_risk, 4), "source": "border_feed"},
        {"name": "route_duration", "impact": round(route_duration_risk, 4), "source": "maps"},
        {"name": "driver_reliability", "impact": round(driver_reliability_risk, 4), "source": "driver_history"},
        {"name": "delay_history", "impact": round(delay_history_risk, 4), "source": "shipment_history"},
        {"name": "customer_sla", "impact": round(customer_sla_risk, 4), "source": "sla"},
        {"name": "night_driving", "impact": round(night_driving_risk, 4), "source": "time"},
        {"name": "high_risk_zones", "impact": round(high_risk_zone_score, 4), "source": "security_feed"},
        {"name": "route_deviation", "impact": round(data.route_deviation, 4), "source": "tracking"},
    ]
    high = [f for f in factors if f["impact"] >= 0.5]
    recommendations: list[str] = []
    if high:
        why = ", ".join(f"{f['name']}={f['impact']}" for f in high[:3])
        explanation = f"High risk drivers detected: {why}"
        if any(f["name"] in {"traffic", "route_duration", "border_congestion"} for f in high):
            recommendations.append("Reroute through alternate corridor")
        if any(f["name"] in {"weather", "night_driving"} for f in high):
            recommendations.append("Delay departure window or adjust route timing")
        if any(f["name"] in {"customer_sla", "delay_history"} for f in high):
            recommendations.append("Notify customer proactively")
    else:
        explanation = "No dominant high-risk external signal detected."
        recommendations.append("Proceed with standard operations")

    return IntelligenceResult(
        provider="local",
        model="weighted-logistics-v1",
        risk_score=round(risk_score, 4),
        delay_probability=round(delay_probability, 4),
        anomaly_score=round(anomaly_score, 4),
        confidence_score=round(confidence_score, 4),
        explanation=explanation,
        factors=factors,
        output_payload={
            "scoring_version": "v2-real-signals",
            "risk_level": "high" if risk_score >= 0.66 else ("medium" if risk_score >= 0.33 else "low"),
            "reasons": [f"{f['name']}:{f['impact']}" for f in high[:4]],
            "recommendations": recommendations[:3],
        },
        cost_usd=0.0,
    )

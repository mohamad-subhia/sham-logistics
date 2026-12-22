"""Shipment intelligence pipeline — enriches AI input with live signals then runs provider chain."""

from __future__ import annotations

from datetime import datetime, timezone

from app.ai.observability import AI_INFERENCE_LATENCY
from app.ai.services.external_signals import ExternalSignalsService
from app.ai.types import IntelligenceInput, IntelligenceResult
from app.ai.providers.fallback_provider import ProviderChain


class ShipmentIntelligencePipeline:
    """Orchestrates external signal fetch + LLM/local scoring for one shipment."""

    def __init__(self) -> None:
        # Provider fallback chain (OpenAI → Anthropic → Gemini → local).
        self.providers = ProviderChain()
        # Google Maps / weather / ETA signal fetcher with cache and cost guards.
        self.signals = ExternalSignalsService()

    async def run(self, payload: IntelligenceInput) -> IntelligenceResult:
        """Execute full intelligence pass: enrich context, pick provider tier, return scores."""
        with AI_INFERENCE_LATENCY.labels("provider_chain").time():
            origin = payload.context.get("origin", {}) or {}
            destination = payload.context.get("destination", {}) or {}

            # When both endpoints exist, pull traffic, ETA, and weather into payload.
            if origin and destination:
                origin_ctx = {**origin, "tenant_id": payload.tenant_id}
                destination_ctx = {**destination, "tenant_id": payload.tenant_id}
                traffic = await self.signals.get_route_traffic_signals(origin_ctx, destination_ctx)
                eta = await self.signals.get_eta_prediction(origin_ctx, destination_ctx)
                weather = await self.signals.get_weather_risk(
                    float(origin.get("lat", 0.0)),
                    float(origin.get("lng", 0.0)),
                    tenant_id=payload.tenant_id,
                )
                payload.distance_km = max(
                    payload.distance_km,
                    float(traffic.get("distance_meters", 0.0)) / 1000.0,
                )
                payload.traffic_level = max(
                    payload.traffic_level, float(traffic.get("congestion_level", 0.0))
                )
                payload.weather_score = max(
                    payload.weather_score, float(weather.get("weather_risk", 0.0))
                )
                # Long ETA (>5h) increases route-duration risk factor.
                payload.context["route_duration_risk"] = min(
                    1.0, float(eta.get("eta_minutes", 0.0)) / 300.0
                )
                payload.context["traffic_signals"] = traffic
                payload.context["weather_signals"] = weather
                payload.context["eta_prediction"] = eta
                payload.context["recommendation_seed"] = {
                    "heavy_congestion": float(traffic.get("congestion_level", 0.0)) > 0.55,
                    "weather_alert": float(weather.get("weather_risk", 0.0)) > 0.5,
                }

            # Flag critical shipments → prefer paid LLM providers in ProviderChain.
            payload.context["task_critical"] = bool(
                payload.context.get("sla_risk")
                or payload.context.get("anomaly_detected")
                or payload.context.get("shipment_priority", 0) >= 0.9
            )
            # Medium complexity → default cloud provider + local fallback.
            payload.context["medium_reasoning"] = bool(
                payload.traffic_level > 0.4 or payload.weather_score > 0.4
            )

            result = await self.providers.analyze(payload)

            # Merge pipeline-derived reasons/recommendations with provider output.
            reasons = list(result.output_payload.get("reasons", []))
            recommendations = list(result.output_payload.get("recommendations", []))
            if payload.context.get("recommendation_seed", {}).get("heavy_congestion"):
                reasons.append("Heavy congestion detected on preferred corridor")
                recommendations.append("Reroute through alternate corridor")
            if payload.context.get("recommendation_seed", {}).get("weather_alert"):
                reasons.append("Weather risk elevated on route")
                recommendations.append("Notify customer proactively")
            result.output_payload["reasons"] = reasons[:6]
            result.output_payload["recommendations"] = list(dict.fromkeys(recommendations))[:4]
            return result

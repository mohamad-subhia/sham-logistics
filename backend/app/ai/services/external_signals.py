"""Cached, cost-aware wrappers for maps, traffic, geocoding, and weather external APIs."""

from __future__ import annotations

import asyncio
import logging
import math
from datetime import datetime, timezone
from typing import Any

import httpx

from app.ai.observability import (
    CACHE_ACCESS,
    EXTERNAL_API_FAILURES,
    EXTERNAL_API_LATENCY,
    EXTERNAL_API_RETRIES,
    EXTERNAL_API_TIMEOUTS,
)
from app.ai.services.cost_policy import tenant_cost_policy
from app.core.cache_service import cache_service
from app.core.config import settings

logger = logging.getLogger(__name__)


class ExternalSignalsService:
    """Fetches route/traffic/weather/geocode signals with cache, stale fallback, quotas, and coalescing."""

    _semaphore = asyncio.Semaphore(max(1, settings.EXTERNAL_SIGNALS_MAX_CONCURRENCY))
    _last_external_call_at: dict[str, float] = {}
    _inflight_requests: dict[str, asyncio.Task] = {}

    @staticmethod
    def _stale_key(cache_key: str) -> str:
        return f"{cache_key}:stale"

    async def _get_cached_or_stale(self, cache_key: str, label: str) -> dict[str, Any] | None:
        cached = await cache_service.get(cache_key)
        if cached:
            CACHE_ACCESS.labels(label, "hit").inc()
            return cached
        stale = await cache_service.get(self._stale_key(cache_key))
        if stale:
            CACHE_ACCESS.labels(label, "stale_hit").inc()
            return stale
        CACHE_ACCESS.labels(label, "miss").inc()
        return None

    async def _set_cache_and_stale(
        self,
        cache_key: str,
        value: dict[str, Any],
        *,
        ttl_seconds: int,
    ) -> None:
        await cache_service.set(cache_key, value, ttl_seconds=ttl_seconds)
        await cache_service.set(
            self._stale_key(cache_key),
            value,
            ttl_seconds=settings.EXTERNAL_SIGNALS_STALE_FALLBACK_TTL_SECONDS,
        )

    @staticmethod
    def _heuristic_distance_duration(origin: dict[str, Any], destination: dict[str, Any]) -> dict[str, float]:
        lat1 = float(origin.get("lat") or 0.0)
        lng1 = float(origin.get("lng") or 0.0)
        lat2 = float(destination.get("lat") or 0.0)
        lng2 = float(destination.get("lng") or 0.0)
        if lat1 == 0.0 and lng1 == 0.0 and lat2 == 0.0 and lng2 == 0.0:
            return {"distance_meters": 0.0, "duration_seconds": 0.0, "duration_in_traffic_seconds": 0.0}
        earth_radius_m = 6371000.0
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        d_phi = math.radians(lat2 - lat1)
        d_lam = math.radians(lng2 - lng1)
        a = (math.sin(d_phi / 2) ** 2) + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lam / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(max(1.0 - a, 0.0)))
        distance = max(0.0, earth_radius_m * c)
        # Conservative speed for test mode fallback.
        base_speed_mps = 12.5
        duration = distance / base_speed_mps if base_speed_mps > 0 else 0.0
        return {
            "distance_meters": round(distance, 2),
            "duration_seconds": round(duration, 2),
            "duration_in_traffic_seconds": round(duration * 1.2, 2),
        }

    async def _allow_external_call(self, tenant_id: str, operation: str) -> bool:
        if not settings.EXTERNAL_SIGNALS_COST_SAVER_MODE:
            return True
        strategy = await tenant_cost_policy.evaluate_cost_strategy(tenant_id)
        action = str(strategy.get("action", "allow"))
        reason = str(strategy.get("reason", "unspecified"))
        if action == "block":
            logger.warning(
                "external_api_call tenant_id=%s endpoint=%s blocked=predictive_block reason=%s risk=%.3f",
                tenant_id,
                operation,
                reason,
                float(strategy.get("risk_score", 0.0)),
            )
            return False
        if action == "heuristic_only":
            logger.info(
                "external_api_call tenant_id=%s endpoint=%s blocked=heuristic_only reason=%s risk=%.3f",
                tenant_id,
                operation,
                reason,
                float(strategy.get("risk_score", 0.0)),
            )
            return False
        if not await tenant_cost_policy.global_external_calls_allowed():
            logger.warning("external_api_call tenant_id=%s endpoint=%s blocked=global_circuit_breaker", tenant_id, operation)
            return False
        if await tenant_cost_policy.should_force_fallback_mode(tenant_id):
            logger.warning("external_api_call tenant_id=%s endpoint=%s blocked=failsafe_mode", tenant_id, operation)
            return False
        tenant_ratio = await tenant_cost_policy.tenant_budget_ratio(tenant_id)
        global_ratio = await tenant_cost_policy.global_budget_ratio()
        dynamic_interval = max(
            0.1,
            settings.EXTERNAL_SIGNALS_MIN_CALL_INTERVAL_SECONDS
            * (1.0 + max(tenant_ratio, global_ratio) * 5.0),
        )
        now_ts = datetime.now(timezone.utc).timestamp()
        key = f"{tenant_id}:{operation}"
        last_ts = self._last_external_call_at.get(key, 0.0)
        if (now_ts - last_ts) < dynamic_interval:
            logger.info("external_api_call tenant_id=%s endpoint=%s blocked=debounce", tenant_id, operation)
            return False
        self._last_external_call_at[key] = now_ts
        return True

    async def _coalesce(self, key: str, coro_factory):
        existing = self._inflight_requests.get(key)
        if existing and not existing.done():
            return await existing
        task = asyncio.create_task(coro_factory())
        self._inflight_requests[key] = task
        try:
            return await task
        finally:
            current = self._inflight_requests.get(key)
            if current is task:
                self._inflight_requests.pop(key, None)

    async def _request_with_retry(
        self,
        *,
        provider: str,
        operation: str,
        url: str,
        params: dict[str, Any] | None = None,
        json_payload: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        method: str = "GET",
    ) -> dict[str, Any] | None:
        max_retries = max(1, settings.EXTERNAL_SIGNALS_MAX_RETRIES)
        base_delay = max(0.1, settings.EXTERNAL_SIGNALS_BASE_DELAY_SECONDS)
        timeout = max(1.0, settings.EXTERNAL_SIGNALS_TIMEOUT_SECONDS)
        async with self._semaphore:
            for attempt in range(1, max_retries + 1):
                try:
                    async with httpx.AsyncClient(timeout=timeout) as client:
                        with EXTERNAL_API_LATENCY.labels(provider, operation).time():
                            response = await client.request(
                                method=method,
                                url=url,
                                params=params,
                                json=json_payload,
                                headers=headers,
                            )
                        response.raise_for_status()
                        return response.json()
                except httpx.TimeoutException:
                    EXTERNAL_API_TIMEOUTS.labels(provider, operation).inc()
                    EXTERNAL_API_FAILURES.labels(provider, operation, "timeout").inc()
                except Exception as exc:
                    EXTERNAL_API_FAILURES.labels(provider, operation, "error").inc()
                    logger.warning(
                        "External API failure provider=%s op=%s attempt=%d err=%s",
                        provider,
                        operation,
                        attempt,
                        exc,
                    )
                if attempt < max_retries:
                    EXTERNAL_API_RETRIES.labels(provider, operation).inc()
                    await asyncio.sleep(min(3.0, base_delay * (2 ** (attempt - 1))))
        return None

    @staticmethod
    def _normalize_traffic_congestion(distance_m: float, duration_s: float, traffic_duration_s: float) -> float:
        if distance_m <= 0 or duration_s <= 0:
            return 0.2
        delta = max(0.0, traffic_duration_s - duration_s)
        ratio = delta / max(duration_s, 1.0)
        return max(0.0, min(1.0, ratio))

    async def get_route_distance(self, origin: dict[str, Any], destination: dict[str, Any]) -> dict[str, Any]:
        """Distance and duration between two points via Google Distance Matrix or haversine fallback."""
        tenant_id = str(origin.get("tenant_id") or destination.get("tenant_id") or "global")
        cache_key = cache_service.tenant_key(tenant_id, "signals", "distance", str(origin), str(destination))
        cached = await self._get_cached_or_stale(cache_key, "distance")
        if cached:
            logger.info(
                "external_api_call tenant_id=%s endpoint=distance_matrix cost_estimate=0 cache=hit",
                tenant_id,
            )
            return cached
        heuristic = self._heuristic_distance_duration(origin, destination)
        if not settings.GOOGLE_MAPS_API_KEY:
            return heuristic
        if not await self._allow_external_call(tenant_id, "distance_matrix"):
            return heuristic
        if not await tenant_cost_policy.allow_route_call(tenant_id):
            logger.warning("external_api_call tenant_id=%s endpoint=distance_matrix blocked=quota", tenant_id)
            return heuristic
        payload = await self._coalesce(
            f"{tenant_id}:distance_matrix:{origin.get('lat')}:{origin.get('lng')}:{destination.get('lat')}:{destination.get('lng')}",
            lambda: self._request_with_retry(
                provider="google_maps",
                operation="distance_matrix",
                url="https://maps.googleapis.com/maps/api/distancematrix/json",
                params={
                    "origins": f"{origin.get('lat')},{origin.get('lng')}",
                    "destinations": f"{destination.get('lat')},{destination.get('lng')}",
                    "departure_time": "now",
                    "traffic_model": "best_guess",
                    "key": settings.GOOGLE_MAPS_API_KEY,
                },
            ),
        )
        if payload and payload.get("rows"):
            element = payload["rows"][0]["elements"][0]
            result = {
                "distance_meters": float(element.get("distance", {}).get("value", 0)),
                "duration_seconds": float(element.get("duration", {}).get("value", 0)),
                "duration_in_traffic_seconds": float(
                    element.get("duration_in_traffic", {}).get("value", element.get("duration", {}).get("value", 0))
                ),
            }
            await self._set_cache_and_stale(
                cache_key,
                result,
                ttl_seconds=settings.EXTERNAL_SIGNALS_ROUTE_CACHE_TTL_SECONDS,
            )
            await tenant_cost_policy.consume_external_cost(tenant_id, 0.005, api_type="distance_matrix")
            logger.info(
                "external_api_call tenant_id=%s endpoint=distance_matrix cost_estimate=0.005 cache=miss",
                tenant_id,
            )
            return result
        return heuristic

    async def get_route_traffic_signals(self, origin: dict[str, Any], destination: dict[str, Any]) -> dict[str, Any]:
        """Rich route data (traffic, polyline, alternatives) from Routes API or heuristic fallback."""
        tenant_id = str(origin.get("tenant_id") or destination.get("tenant_id") or "global")
        cache_key = cache_service.tenant_key(tenant_id, "signals", "traffic", str(origin), str(destination))
        cached = await self._get_cached_or_stale(cache_key, "traffic")
        if cached:
            logger.info("external_api_call tenant_id=%s endpoint=routes cost_estimate=0 cache=hit", tenant_id)
            return cached
        heuristic_distance = self._heuristic_distance_duration(origin, destination)
        heuristic_traffic = {
            **heuristic_distance,
            "congestion_level": 0.25,
            "alternative_route_delay_seconds": 0.0,
            "route_polyline": None,
            "road_closures": [],
        }
        if not settings.GOOGLE_MAPS_API_KEY:
            return heuristic_traffic
        if not await self._allow_external_call(tenant_id, "routes_api"):
            return heuristic_traffic
        if not await tenant_cost_policy.allow_route_call(tenant_id):
            logger.warning("external_api_call tenant_id=%s endpoint=routes blocked=quota", tenant_id)
            return heuristic_traffic
        route_payload = await self._coalesce(
            f"{tenant_id}:routes_api:{origin.get('lat')}:{origin.get('lng')}:{destination.get('lat')}:{destination.get('lng')}",
            lambda: self._request_with_retry(
                provider="google_maps",
                operation="routes_api",
                url="https://routes.googleapis.com/directions/v2:computeRoutes",
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": settings.GOOGLE_MAPS_API_KEY,
                    "X-Goog-FieldMask": "routes.duration,routes.staticDuration,routes.distanceMeters,routes.polyline.encodedPolyline,routes.routeLabels,routes.travelAdvisory",
                },
                json_payload={
                    "origin": {"location": {"latLng": {"latitude": origin.get("lat"), "longitude": origin.get("lng")}}},
                    "destination": {"location": {"latLng": {"latitude": destination.get("lat"), "longitude": destination.get("lng")}}},
                    "travelMode": "DRIVE",
                    "routingPreference": "TRAFFIC_AWARE_OPTIMAL",
                    "computeAlternativeRoutes": True,
                },
            ),
        )
        if not route_payload or not route_payload.get("routes"):
            return heuristic_traffic
        routes = route_payload["routes"]
        primary = routes[0]
        duration_s = float(str(primary.get("staticDuration", "0s")).replace("s", "") or 0.0)
        traffic_duration_s = float(str(primary.get("duration", "0s")).replace("s", "") or duration_s)
        alt_delays = []
        for alt in routes[1:]:
            alt_duration = float(str(alt.get("duration", "0s")).replace("s", "") or traffic_duration_s)
            alt_delays.append(max(0.0, alt_duration - traffic_duration_s))
        travel_advisory = primary.get("travelAdvisory", {}) or {}
        result = {
            "distance_meters": float(primary.get("distanceMeters", 0)),
            "duration_seconds": duration_s,
            "duration_in_traffic_seconds": traffic_duration_s,
            "congestion_level": self._normalize_traffic_congestion(
                float(primary.get("distanceMeters", 0)), duration_s, traffic_duration_s
            ),
            "alternative_route_delay_seconds": max(alt_delays) if alt_delays else 0.0,
            "route_polyline": (primary.get("polyline", {}) or {}).get("encodedPolyline"),
            "road_closures": travel_advisory.get("speedReadingIntervals", []),
        }
        await self._set_cache_and_stale(
            cache_key,
            result,
            ttl_seconds=settings.EXTERNAL_SIGNALS_ROUTE_CACHE_TTL_SECONDS,
        )
        await tenant_cost_policy.consume_external_cost(tenant_id, 0.01, api_type="routes_api")
        logger.info("external_api_call tenant_id=%s endpoint=routes cost_estimate=0.01 cache=miss", tenant_id)
        return result

    async def get_eta_prediction(self, origin: dict[str, Any], destination: dict[str, Any]) -> dict[str, Any]:
        """Customer-facing ETA derived from traffic-aware duration (reuses route traffic signals)."""
        traffic = await self.get_route_traffic_signals(origin, destination)
        eta_sec = float(traffic.get("duration_in_traffic_seconds", 0))
        return {
            "eta_seconds": eta_sec,
            "eta_minutes": round(eta_sec / 60.0, 2),
            "eta_at_utc": (
                datetime.now(timezone.utc).timestamp() + eta_sec
            ),
            "congestion_level": float(traffic.get("congestion_level", 0.2)),
        }

    async def reverse_geocode(self, lat: float, lng: float, tenant_id: str = "global") -> str:
        """Human-readable address for coordinates; falls back to lat/lng string when API blocked."""
        cache_key = cache_service.tenant_key(tenant_id, "signals", "geocode", f"{lat:.5f}", f"{lng:.5f}")
        cached = await self._get_cached_or_stale(cache_key, "geocode")
        if cached:
            logger.info("external_api_call tenant_id=%s endpoint=geocode cost_estimate=0 cache=hit", tenant_id)
            return str(cached.get("address", ""))
        if not settings.GOOGLE_MAPS_API_KEY:
            return f"{lat:.4f}, {lng:.4f}"
        if not await self._allow_external_call(tenant_id, "geocode"):
            return f"{lat:.4f}, {lng:.4f}"
        if not await tenant_cost_policy.allow_geocode_call(tenant_id):
            logger.warning("external_api_call tenant_id=%s endpoint=geocode blocked=quota", tenant_id)
            return f"{lat:.4f}, {lng:.4f}"
        payload = await self._coalesce(
            f"{tenant_id}:reverse_geocode:{lat:.5f}:{lng:.5f}",
            lambda: self._request_with_retry(
                provider="google_maps",
                operation="geocode",
                url="https://maps.googleapis.com/maps/api/geocode/json",
                params={
                    "latlng": f"{lat},{lng}",
                    "key": settings.GOOGLE_MAPS_API_KEY,
                },
            ),
        )
        if payload and payload.get("results"):
            address = payload["results"][0].get("formatted_address", "")
            await self._set_cache_and_stale(
                cache_key,
                {"address": address},
                ttl_seconds=settings.EXTERNAL_SIGNALS_GEOCODE_CACHE_TTL_SECONDS,
            )
            await tenant_cost_policy.consume_external_cost(tenant_id, 0.002, api_type="reverse_geocode")
            logger.info("external_api_call tenant_id=%s endpoint=geocode cost_estimate=0.002 cache=miss", tenant_id)
            return address
        return f"{lat:.4f}, {lng:.4f}"

    async def get_weather_risk(self, lat: float, lng: float, tenant_id: str = "global") -> dict[str, Any]:
        """Normalized weather risk score and factor labels from OpenWeather for AI/routing inputs."""
        cache_key = cache_service.tenant_key(tenant_id, "signals", "weather", f"{lat:.3f}", f"{lng:.3f}")
        cached = await self._get_cached_or_stale(cache_key, "weather")
        if cached:
            logger.info("external_api_call tenant_id=%s endpoint=openweather cost_estimate=0 cache=hit", tenant_id)
            return cached
        if not settings.OPENWEATHER_API_KEY:
            return {"weather_risk": 0.2, "factors": ["weather_unavailable"]}
        if not await self._allow_external_call(tenant_id, "openweather"):
            return {"weather_risk": 0.2, "factors": ["weather_debounced"]}
        payload = await self._coalesce(
            f"{tenant_id}:openweather:{lat:.3f}:{lng:.3f}",
            lambda: self._request_with_retry(
                provider="openweather",
                operation="current_weather",
                url="https://api.openweathermap.org/data/2.5/weather",
                params={"lat": lat, "lon": lng, "appid": settings.OPENWEATHER_API_KEY, "units": "metric"},
            ),
        )
        if not payload:
            return {"weather_risk": 0.2, "factors": ["weather_unavailable"]}
        weather_main = (payload.get("weather") or [{}])[0].get("main", "").lower()
        weather_desc = (payload.get("weather") or [{}])[0].get("description", "").lower()
        wind = float((payload.get("wind") or {}).get("speed", 0.0))
        visibility = float(payload.get("visibility", 10000.0))
        temp = float((payload.get("main") or {}).get("temp", 20.0))
        rain = float(((payload.get("rain") or {}).get("1h")) or 0.0)
        snow = float(((payload.get("snow") or {}).get("1h")) or 0.0)
        risk = 0.0
        reasons: list[str] = []
        if rain > 0:
            risk += min(0.28, rain / 20.0)
            reasons.append("rain")
        if snow > 0:
            risk += min(0.35, snow / 10.0)
            reasons.append("snow")
        if "fog" in weather_main or "mist" in weather_desc or visibility < 3000:
            risk += 0.22
            reasons.append("fog_or_low_visibility")
        if "thunderstorm" in weather_main or "storm" in weather_desc:
            risk += 0.3
            reasons.append("storm")
        if wind > 12:
            risk += min(0.22, (wind - 12) / 30.0)
            reasons.append("high_wind")
        if temp < -5 or temp > 40:
            risk += 0.15
            reasons.append("temperature_extreme")
        result = {
            "weather_risk": max(0.0, min(1.0, round(risk, 4))),
            "factors": reasons,
            "raw": {
                "main": weather_main,
                "description": weather_desc,
                "wind_speed": wind,
                "visibility": visibility,
                "temperature": temp,
                "rain_1h": rain,
                "snow_1h": snow,
            },
        }
        await self._set_cache_and_stale(
            cache_key,
            result,
            ttl_seconds=settings.EXTERNAL_SIGNALS_SEARCH_CACHE_TTL_SECONDS,
        )
        await tenant_cost_policy.consume_external_cost(tenant_id, 0.001, api_type="openweather")
        logger.info("external_api_call tenant_id=%s endpoint=openweather cost_estimate=0.001 cache=miss", tenant_id)
        return result

    async def weather_score(self, lat: float, lng: float, tenant_id: str = "global") -> float:
        """Scalar weather risk for pipelines that expect a single 0–1 score."""
        try:
            return float((await self.get_weather_risk(lat, lng, tenant_id=tenant_id)).get("weather_risk", 0.2))
        except Exception:
            return 0.2

    async def traffic_level(self, origin: dict[str, Any], destination: dict[str, Any]) -> float:
        """Congestion level 0–1 along the route for real-time AI gating in tracking."""
        try:
            signals = await self.get_route_traffic_signals(origin, destination)
            return float(signals.get("congestion_level", 0.25))
        except Exception:
            return 0.25

    async def border_congestion(self, origin: dict[str, Any], destination: dict[str, Any]) -> float:
        """Heuristic cross-border delay risk when origin and destination countries differ."""
        country_from = str(origin.get("country", "")).upper()
        country_to = str(destination.get("country", "")).upper()
        if country_from and country_to and country_from != country_to:
            return 0.35
        return 0.15

    async def geopolitical_risk(self, lat: float, lng: float) -> float:
        """Placeholder geopolitical risk by location (reserved for future data sources)."""
        return 0.10

    async def theft_risk(self, lat: float, lng: float) -> float:
        """Placeholder cargo theft risk by location (reserved for future data sources)."""
        return 0.08

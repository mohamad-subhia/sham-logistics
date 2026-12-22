"""Per-tenant and global AI/external API cost budgets, quotas, and predictive guardrails in Redis."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from app.core.config import settings
from app.core.redis import RedisManager


class TenantCostPolicy:
    """Enforces daily budgets, rate limits, and risk-based blocking for external API spend per tenant."""

    @staticmethod
    def _today_suffix() -> str:
        """UTC date suffix for Redis keys that roll over at midnight."""
        return datetime.now(timezone.utc).strftime("%Y%m%d")

    async def _incr_with_window(self, key: str, ttl_seconds: int) -> int:
        """Atomically increment a counter and set TTL on first use (sliding window quotas)."""
        redis = await RedisManager.get_instance()
        value = await redis.incr(key)
        if value == 1:
            await redis.expire(key, max(ttl_seconds, 1))
        return int(value)

    async def _global_daily_cost(self) -> float:
        """Read today's accumulated global external spend (EUR) from Redis."""
        redis = await RedisManager.get_instance()
        global_key = f"budget:global:external:eur:{self._today_suffix()}"
        return float(await redis.get(global_key) or 0.0)

    async def global_budget_ratio(self) -> float:
        """Ratio of global daily spend to configured global budget (for circuit breakers)."""
        budget = max(float(settings.GLOBAL_EXTERNAL_DAILY_BUDGET_EUR), 0.000001)
        return await self._global_daily_cost() / budget

    async def tenant_budget_ratio(self, tenant_id: str) -> float:
        """Ratio of tenant's daily external spend to tenant AI budget (USD)."""
        now = datetime.now(timezone.utc)
        day_key = f"budget:{tenant_id}:external:usd:{now.strftime('%Y%m%d')}"
        redis = await RedisManager.get_instance()
        current = float(await redis.get(day_key) or 0.0)
        budget = max(float(settings.TENANT_DAILY_AI_BUDGET_USD), 0.000001)
        return current / budget

    async def global_external_calls_allowed(self) -> bool:
        """Whether global spend is below the hard block threshold so external calls may proceed."""
        ratio = await self.global_budget_ratio()
        return ratio < float(settings.GLOBAL_EXTERNAL_COST_BLOCK_RATIO)

    async def _tenant_daily_cost(self, tenant_id: str) -> float:
        """Read tenant's accumulated external API cost for today (USD)."""
        now = datetime.now(timezone.utc)
        day_key = f"budget:{tenant_id}:external:usd:{now.strftime('%Y%m%d')}"
        redis = await RedisManager.get_instance()
        return float(await redis.get(day_key) or 0.0)

    async def projected_end_of_day_cost(self, tenant_id: str) -> float:
        """Extrapolate end-of-day spend from recent cost trace to catch budget breaches early."""
        now = datetime.now(timezone.utc)
        redis = await RedisManager.get_instance()
        trace_key = f"cost:trace:{tenant_id}:{self._today_suffix()}"
        rows = await redis.lrange(trace_key, 0, 300)
        parsed: list[tuple[datetime, float]] = []
        for row in rows:
            try:
                ts_s, _tid, _api, cost_s = str(row).split("|", 3)
                ts = datetime.fromisoformat(ts_s.replace("Z", "+00:00"))
                parsed.append((ts, float(cost_s)))
            except Exception:
                continue
        current = await self._tenant_daily_cost(tenant_id)
        if len(parsed) < 2:
            return current
        parsed.sort(key=lambda x: x[0])
        start_ts = parsed[0][0]
        elapsed_sec = max((now - start_ts).total_seconds(), 1.0)
        cost_in_window = sum(p[1] for p in parsed)
        rate = cost_in_window / elapsed_sec
        end_of_day = now.replace(hour=23, minute=59, second=59, microsecond=0)
        remaining_sec = max((end_of_day - now).total_seconds(), 0.0)
        return current + (rate * remaining_sec)

    async def tenant_anomaly_probability(self, tenant_id: str) -> float:
        """Score burst/repeated API patterns in the last 2 minutes (abuse or runaway jobs)."""
        now = datetime.now(timezone.utc)
        redis = await RedisManager.get_instance()
        trace_key = f"cost:trace:{tenant_id}:{self._today_suffix()}"
        rows = await redis.lrange(trace_key, 0, 120)
        parsed: list[tuple[datetime, str]] = []
        for row in rows:
            try:
                ts_s, _tid, api_type, _cost_s = str(row).split("|", 3)
                ts = datetime.fromisoformat(ts_s.replace("Z", "+00:00"))
                parsed.append((ts, api_type))
            except Exception:
                continue
        if not parsed:
            return 0.0
        recent = [p for p in parsed if (now - p[0]).total_seconds() <= 120]
        if not recent:
            return 0.0
        burst_score = min(1.0, len(recent) / 12.0)
        type_counts: dict[str, int] = {}
        for _ts, api_type in recent:
            type_counts[api_type] = type_counts.get(api_type, 0) + 1
        same_type_ratio = max(type_counts.values(), default=1) / max(len(recent), 1)
        return max(0.0, min(1.0, 0.7 * burst_score + 0.3 * same_type_ratio))

    async def tenant_risk_score(self, tenant_id: str) -> float:
        """Composite risk from tenant/global ratios, projection, and anomaly (drives strategy tiers)."""
        tenant_ratio = await self.tenant_budget_ratio(tenant_id)
        global_ratio = await self.global_budget_ratio()
        projected = await self.projected_end_of_day_cost(tenant_id)
        projected_ratio = projected / max(float(settings.TENANT_DAILY_AI_BUDGET_USD), 0.000001)
        anomaly = await self.tenant_anomaly_probability(tenant_id)
        score = (
            0.35 * min(1.5, tenant_ratio)
            + 0.20 * min(1.5, global_ratio)
            + 0.30 * min(1.5, projected_ratio)
            + 0.15 * anomaly
        )
        return max(0.0, min(1.5, score))

    async def evaluate_cost_strategy(
        self, tenant_id: str
    ) -> dict[str, Literal["safe", "warning", "high_risk", "blocked"] | float | str]:
        """Map risk signals to level/action/reason so callers can allow, cache-first, heuristic-only, or block."""
        projected = await self.projected_end_of_day_cost(tenant_id)
        projected_ratio = projected / max(float(settings.TENANT_DAILY_AI_BUDGET_USD), 0.000001)
        risk = await self.tenant_risk_score(tenant_id)
        tenant_ratio = await self.tenant_budget_ratio(tenant_id)
        global_ratio = await self.global_budget_ratio()
        anomaly_prob = await self.tenant_anomaly_probability(tenant_id)

        reason = "normal_operation"
        if not await self.global_external_calls_allowed():
            reason = "global_budget_exhausted"
            return {
                "level": "blocked",
                "action": "block",
                "reason": reason,
                "risk_score": risk,
                "projected_end_of_day_cost": projected,
                "projected_ratio": projected_ratio,
            }
        if risk >= 1.0 or projected_ratio >= 1.0:
            reason = "projected_breach" if projected_ratio >= 1.0 else "risk_score_critical"
            return {
                "level": "blocked",
                "action": "block",
                "reason": reason,
                "risk_score": risk,
                "projected_end_of_day_cost": projected,
                "projected_ratio": projected_ratio,
            }
        if risk >= 0.8 or projected_ratio >= 0.9:
            if projected_ratio >= 0.9:
                reason = "projected_near_breach"
            elif anomaly_prob >= 0.7:
                reason = "burst_anomaly"
            else:
                reason = "high_risk_trajectory"
            return {
                "level": "high_risk",
                "action": "heuristic_only",
                "reason": reason,
                "risk_score": risk,
                "projected_end_of_day_cost": projected,
                "projected_ratio": projected_ratio,
            }
        if risk >= 0.55 or projected_ratio >= 0.75:
            if tenant_ratio >= float(settings.TENANT_AI_BUDGET_FAILSAFE_RATIO):
                reason = "tenant_budget_pressure"
            elif global_ratio >= float(settings.GLOBAL_EXTERNAL_COST_WARN_RATIO):
                reason = "global_budget_pressure"
            elif anomaly_prob >= 0.5:
                reason = "anomaly_probability_elevated"
            else:
                reason = "cost_trajectory_warning"
            return {
                "level": "warning",
                "action": "cache_first",
                "reason": reason,
                "risk_score": risk,
                "projected_end_of_day_cost": projected,
                "projected_ratio": projected_ratio,
            }
        return {
            "level": "safe",
            "action": "allow",
            "reason": reason,
            "risk_score": risk,
            "projected_end_of_day_cost": projected,
            "projected_ratio": projected_ratio,
        }

    async def allow_route_call(self, tenant_id: str) -> bool:
        """Check global budget plus per-minute and per-day route API quotas for the tenant."""
        if not await self.global_external_calls_allowed():
            return False
        now = datetime.now(timezone.utc)
        minute_key = f"quota:{tenant_id}:route:minute:{now.strftime('%Y%m%d%H%M')}"
        day_key = f"quota:{tenant_id}:route:day:{now.strftime('%Y%m%d')}"
        m = await self._incr_with_window(minute_key, 120)
        d = await self._incr_with_window(day_key, 86400 * 2)
        return (
            m <= settings.TENANT_ROUTE_REQUESTS_PER_MINUTE_LIMIT
            and d <= settings.TENANT_ROUTE_REQUESTS_PER_DAY_LIMIT
        )

    async def allow_geocode_call(self, tenant_id: str) -> bool:
        """Check global budget and daily geocoding quota before reverse-geocode calls."""
        if not await self.global_external_calls_allowed():
            return False
        now = datetime.now(timezone.utc)
        day_key = f"quota:{tenant_id}:geocode:day:{now.strftime('%Y%m%d')}"
        d = await self._incr_with_window(day_key, 86400 * 2)
        return d <= settings.TENANT_GEOCODING_REQUESTS_PER_DAY_LIMIT

    async def consume_external_cost(self, tenant_id: str, cost_usd: float, api_type: str = "unknown") -> float:
        """Record spend on tenant/global budgets, per-API counters, and trace list for analytics and projection."""
        now = datetime.now(timezone.utc)
        day_key = f"budget:{tenant_id}:external:usd:{now.strftime('%Y%m%d')}"
        global_key = f"budget:global:external:eur:{self._today_suffix()}"
        calls_count_key = f"cost:calls:{tenant_id}:{self._today_suffix()}"
        calls_cost_key = f"cost:calls:{tenant_id}:{self._today_suffix()}:{api_type}"
        trace_key = f"cost:trace:{tenant_id}:{self._today_suffix()}"
        redis = await RedisManager.get_instance()
        current = await redis.get(day_key)
        if current is None:
            await redis.set(day_key, "0", ex=86400 * 2)
        global_current = await redis.get(global_key)
        if global_current is None:
            await redis.set(global_key, "0", ex=86400 * 2)
        if cost_usd > 0:
            await redis.incrbyfloat(day_key, float(cost_usd))
            await redis.incrbyfloat(global_key, float(cost_usd))
            await redis.incr(calls_count_key)
            await redis.incr(calls_cost_key)
            await redis.expire(calls_count_key, 86400 * 2)
            await redis.expire(calls_cost_key, 86400 * 2)
            await redis.lpush(
                trace_key,
                f"{datetime.now(timezone.utc).isoformat()}|{tenant_id}|{api_type}|{float(cost_usd):.6f}",
            )
            await redis.ltrim(trace_key, 0, 2000)
            await redis.expire(trace_key, 86400 * 2)
        total_value = await redis.get(day_key)
        return float(total_value or 0.0)

    async def remaining_ai_budget_ok(self, tenant_id: str) -> bool:
        """Simple check that tenant daily external spend has not exceeded the configured cap."""
        now = datetime.now(timezone.utc)
        day_key = f"budget:{tenant_id}:external:usd:{now.strftime('%Y%m%d')}"
        redis = await RedisManager.get_instance()
        current = float(await redis.get(day_key) or 0.0)
        return current <= settings.TENANT_DAILY_AI_BUDGET_USD

    async def should_force_fallback_mode(self, tenant_id: str) -> bool:
        """Whether tenant or global pressure should force heuristic/cache-only external signals."""
        tenant_ratio = await self.tenant_budget_ratio(tenant_id)
        global_ratio = await self.global_budget_ratio()
        return (
            tenant_ratio >= float(settings.TENANT_AI_BUDGET_FAILSAFE_RATIO)
            or global_ratio >= float(settings.GLOBAL_EXTERNAL_COST_WARN_RATIO)
        )


tenant_cost_policy = TenantCostPolicy()

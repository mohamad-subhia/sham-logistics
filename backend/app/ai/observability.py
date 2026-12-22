"""Prometheus metrics for AI pipeline and external signal API calls."""

try:
    from prometheus_client import Counter, Histogram
except Exception:  # pragma: no cover
    # No-op stubs when prometheus_client is unavailable (tests/local).
    class _NoopMetric:
        def labels(self, *args, **kwargs):
            return self

        def inc(self, *args, **kwargs):
            return None

        def time(self):
            from contextlib import nullcontext

            return nullcontext()

    def Counter(*args, **kwargs):  # type: ignore
        return _NoopMetric()

    def Histogram(*args, **kwargs):  # type: ignore
        return _NoopMetric()

EXTERNAL_API_LATENCY = Histogram(
    "external_api_latency_seconds",
    "Latency for external AI signal API calls",
    ["provider", "operation"],
)
EXTERNAL_API_FAILURES = Counter(
    "external_api_failures_total",
    "Count of external API failures",
    ["provider", "operation", "reason"],
)
EXTERNAL_API_TIMEOUTS = Counter(
    "external_api_timeouts_total",
    "Count of external API timeouts",
    ["provider", "operation"],
)
EXTERNAL_API_RETRIES = Counter(
    "external_api_retries_total",
    "Count of external API retries",
    ["provider", "operation"],
)
AI_INFERENCE_LATENCY = Histogram(
    "ai_inference_latency_seconds",
    "Latency for shipment intelligence pipeline inference",
    ["provider_chain"],
)
CACHE_ACCESS = Counter(
    "ai_cache_access_total",
    "Cache access stats for AI signals",
    ["cache_key_type", "result"],
)

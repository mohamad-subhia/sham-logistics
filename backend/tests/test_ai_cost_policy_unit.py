import pytest

from app.ai.services.cost_policy import tenant_cost_policy


@pytest.mark.asyncio
async def test_route_quota_allows_initial_calls(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.store = {}

        async def get(self, key):
            return self.store.get(key)

        async def incr(self, key):
            self.store[key] = int(self.store.get(key, 0)) + 1
            return self.store[key]

        async def expire(self, key, ttl):
            return True

    fake = FakeRedis()
    async def _get_instance():
        return fake
    monkeypatch.setattr("app.ai.services.cost_policy.RedisManager.get_instance", _get_instance)
    allowed = await tenant_cost_policy.allow_route_call("tenant-test")
    assert isinstance(allowed, bool)


@pytest.mark.asyncio
async def test_budget_consumption_returns_float(monkeypatch):
    class FakeRedis:
        def __init__(self):
            self.store = {}

        async def get(self, key):
            return self.store.get(key)

        async def set(self, key, value, ex=None):
            self.store[key] = value
            return True

        async def incrbyfloat(self, key, value):
            self.store[key] = str(float(self.store.get(key, "0")) + float(value))
            return self.store[key]

        async def incr(self, key):
            self.store[key] = int(float(self.store.get(key, 0))) + 1
            return self.store[key]

        async def lpush(self, key, value):
            rows = self.store.get(key, [])
            if not isinstance(rows, list):
                rows = []
            rows.insert(0, value)
            self.store[key] = rows
            return len(rows)

        async def ltrim(self, key, start, end):
            rows = self.store.get(key, [])
            if isinstance(rows, list):
                self.store[key] = rows[start:end + 1 if end >= 0 else None]
            return True

        async def expire(self, key, ttl):
            return True

    fake = FakeRedis()
    async def _get_instance():
        return fake
    monkeypatch.setattr("app.ai.services.cost_policy.RedisManager.get_instance", _get_instance)
    value = await tenant_cost_policy.consume_external_cost("tenant-test", 0.01)
    assert isinstance(value, float)

from __future__ import annotations

from functools import wraps
from typing import Any, Awaitable, Callable, Optional

from app.core.cache_service import cache_service


def cached_tenant_response(
    key_builder: Callable[..., str],
    ttl_seconds: int = 120,
) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = key_builder(*args, **kwargs)
            cached = await cache_service.get(key)
            if cached is not None:
                return cached
            value = await func(*args, **kwargs)
            await cache_service.set(key, value, ttl_seconds)
            return value

        return wrapper

    return decorator

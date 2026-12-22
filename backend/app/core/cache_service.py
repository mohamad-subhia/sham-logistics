from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Optional

from app.core.config import settings
from app.core.redis import RedisManager

logger = logging.getLogger(__name__)


@dataclass
class CacheMetrics:
    hits: int = 0
    misses: int = 0
    sets: int = 0
    deletes: int = 0
    errors: int = 0


class CacheService:
    def __init__(self) -> None:
        self.metrics = CacheMetrics()

    def tenant_key(self, tenant_id: str, *parts: str) -> str:
        suffix = ":".join(p.strip() for p in parts if p and p.strip())
        return f"{settings.REDIS_CACHE_VERSION}:tenant:{tenant_id}:{suffix}"

    async def get(self, key: str) -> Optional[Any]:
        try:
            redis = await RedisManager.get_instance()
            payload = await redis.get(key)
            if payload is None:
                self.metrics.misses += 1
                return None
            self.metrics.hits += 1
            return json.loads(payload)
        except Exception:
            self.metrics.errors += 1
            logger.exception("Cache get failed for key=%s", key)
            return None

    async def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        try:
            redis = await RedisManager.get_instance()
            ttl = ttl_seconds or settings.REDIS_CACHE_DEFAULT_TTL_SECONDS
            await redis.set(key, json.dumps(value, ensure_ascii=False), ex=max(ttl, 1))
            self.metrics.sets += 1
        except Exception:
            self.metrics.errors += 1
            logger.exception("Cache set failed for key=%s", key)

    async def delete(self, key: str) -> None:
        try:
            redis = await RedisManager.get_instance()
            await redis.delete(key)
            self.metrics.deletes += 1
        except Exception:
            self.metrics.errors += 1
            logger.exception("Cache delete failed for key=%s", key)

    async def delete_prefix(self, prefix: str) -> int:
        deleted = 0
        try:
            redis = await RedisManager.get_instance()
            cursor = 0
            pattern = f"{prefix}*"
            while True:
                cursor, keys = await redis.scan(cursor=cursor, match=pattern, count=100)
                if keys:
                    deleted += int(await redis.delete(*keys))
                    self.metrics.deletes += len(keys)
                if cursor == 0:
                    break
        except Exception:
            self.metrics.errors += 1
            logger.exception("Cache delete_prefix failed for prefix=%s", prefix)
        return deleted


cache_service = CacheService()

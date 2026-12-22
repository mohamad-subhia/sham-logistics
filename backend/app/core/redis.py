import redis.asyncio as redis
from typing import Optional
from app.core.config import settings


class RedisManager:
    """Redis connection manager."""
    _instance: Optional[redis.Redis] = None
    _pool: Optional[redis.ConnectionPool] = None

    @classmethod
    async def get_instance(cls) -> redis.Redis:
        """Get or create Redis instance."""
        if cls._instance is None:
            cls._pool = redis.ConnectionPool.from_url(
                settings.REDIS_URL,
                max_connections=settings.REDIS_MAX_CONNECTIONS,
                decode_responses=True,
            )
            cls._instance = redis.Redis(connection_pool=cls._pool)
        return cls._instance

    @classmethod
    async def close(cls):
        """Close Redis connection."""
        if cls._instance:
            await cls._instance.close()
        if cls._pool:
            await cls._pool.disconnect()

    @classmethod
    async def ping(cls) -> bool:
        """Test Redis connection."""
        try:
            instance = await cls.get_instance()
            await instance.ping()
            return True
        except Exception:
            return False


async def get_redis() -> redis.Redis:
    """Dependency to get Redis client."""
    return await RedisManager.get_instance()

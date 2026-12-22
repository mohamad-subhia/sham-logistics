from __future__ import annotations

from uuid import UUID

from app.core.cache_service import cache_service


async def invalidate_tenant_analytics_cache(tenant_id: UUID) -> int:
    prefix = cache_service.tenant_key(str(tenant_id), "analytics")
    return await cache_service.delete_prefix(prefix)


async def invalidate_tenant_dispatch_cache(tenant_id: UUID) -> int:
    prefix = cache_service.tenant_key(str(tenant_id), "dispatch")
    return await cache_service.delete_prefix(prefix)


async def invalidate_shipment_cache(tenant_id: UUID, shipment_id: UUID) -> int:
    prefix = cache_service.tenant_key(str(tenant_id), "shipment", str(shipment_id))
    return await cache_service.delete_prefix(prefix)

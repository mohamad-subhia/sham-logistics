"""Shared helpers for shipment notification emails."""

from __future__ import annotations

import logging
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shipment import Shipment
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)


def loc_city(loc: Optional[dict[str, Any]]) -> str:
    if not loc:
        return "—"
    c = loc.get("city")
    if c:
        s = str(c).strip()
        return s or "—"
    addr = loc.get("address")
    if isinstance(addr, str) and addr.strip():
        return addr.strip().split(",")[0].strip()[:120] or "—"
    return "—"


def status_label(shipment: Shipment) -> str:
    try:
        st = shipment.status
        return st.value if hasattr(st, "value") else str(st)
    except Exception:
        return str(shipment.status)


async def load_tenant(db: AsyncSession, tenant_id: UUID) -> Optional[Tenant]:
    try:
        result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        return result.scalar_one_or_none()
    except Exception as exc:
        logger.debug("Could not load tenant for branding: %s", exc)
        return None

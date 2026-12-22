"""Recipient portal: shipments visible by email linking & explicit memberships."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.customer_membership import CustomerTenantMembership
from app.models.user import User, UserRole
from app.models.shipment import Shipment
from app.models.tenant import Tenant
from app.schemas.portal import PortalShipmentItem, PortalShipmentListResponse, portal_item_from

logger = logging.getLogger(__name__)

router = APIRouter(tags=["recipient-portal"])


@router.get("/shipments", response_model=PortalShipmentListResponse)
async def list_my_shipments_as_recipient(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Recipient / end-customer view: shipments from any company that either
    (a) links this portal account to their tenant-customer profile, or
    (b) set ``notification_email`` to this user's email.

    Allowed only for standalone portal CUSTOMER accounts (tenant_id NULL).
    """
    if (
        current_user.role != UserRole.CUSTOMER
        or current_user.tenant_id is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recipient dashboard is only for portal recipient accounts.",
        )

    email_norm = (current_user.email or "").strip().lower()

    tenant_sub = select(CustomerTenantMembership.tenant_customer_user_id).where(
        CustomerTenantMembership.portal_user_id == current_user.id,
    )

    predicates = [Shipment.customer_id.in_(tenant_sub)]

    if email_norm:
        predicates.append(
            func.lower(func.trim(func.coalesce(Shipment.notification_email, "")))
            == email_norm,
        )

    where_clause = or_(*predicates)

    stmt = (
        select(Shipment)
        .options(selectinload(Shipment.tenant))
        .where(where_clause)
        .order_by(Shipment.created_at.desc())
    )

    try:
        res = await db.execute(stmt)
        rows = res.scalars().unique().all()
    except Exception as exc:
        logger.exception("Portal shipments query failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list shipments",
        )

    tenants_cache: dict[UUID, str] = {}

    async def tenant_name_for(tenant_id: UUID) -> str:
        if tenant_id not in tenants_cache:
            t = await db.get(Tenant, tenant_id)
            tenants_cache[tenant_id] = t.name if t else "(unknown tenant)"
        return tenants_cache[tenant_id]

    items: list[PortalShipmentItem] = []
    seen: set[UUID] = set()
    for s in rows:
        if s.id in seen:
            continue
        seen.add(s.id)
        name = getattr(s.tenant, "name", None) if s.tenant else None
        if name is None:
            name = await tenant_name_for(s.tenant_id)
        items.append(portal_item_from(s, name))

    return PortalShipmentListResponse(items=items, total=len(items))

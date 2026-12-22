"""Create / refresh links between portal recipient users and tenant customer rows."""

from __future__ import annotations

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer_membership import CustomerTenantMembership
from app.models.user import User, UserRole


async def upsert_membership_row(
    db: AsyncSession,
    *,
    portal_user_id,
    tenant_customer_user_id,
    tenant_id,
) -> None:
    stmt = select(CustomerTenantMembership).where(
        and_(
            CustomerTenantMembership.portal_user_id == portal_user_id,
            CustomerTenantMembership.tenant_customer_user_id
            == tenant_customer_user_id,
        )
    )
    row = await db.scalar(stmt)
    if row:
        return
    db.add(
        CustomerTenantMembership(
            portal_user_id=portal_user_id,
            tenant_customer_user_id=tenant_customer_user_id,
            tenant_id=tenant_id,
        )
    )


async def link_matching_tenant_customers_for_portal(
    db: AsyncSession,
    portal_user: User,
) -> None:
    """Called after standalone portal CUSTOMER registers (tenant_id=None)."""
    if portal_user.tenant_id is not None or portal_user.role != UserRole.CUSTOMER:
        return

    normalized = portal_user.email.strip().lower()

    q = await db.execute(
        select(User).where(
            and_(
                User.role == UserRole.CUSTOMER,
                User.tenant_id.is_not(None),
                func.lower(User.email) == normalized,
            )
        )
    )
    tenant_customers = q.scalars().all()
    for tc in tenant_customers:
        await upsert_membership_row(
            db,
            portal_user_id=portal_user.id,
            tenant_customer_user_id=tc.id,
            tenant_id=tc.tenant_id,
        )


async def link_portals_for_new_tenant_customer(
    db: AsyncSession,
    tenant_customer: User,
) -> None:
    """Called after admin/manager adds a CUSTOMER User inside a tenant."""
    if tenant_customer.role != UserRole.CUSTOMER or tenant_customer.tenant_id is None:
        return

    normalized = tenant_customer.email.strip().lower()

    q = await db.execute(
        select(User).where(
            and_(
                User.role == UserRole.CUSTOMER,
                User.tenant_id.is_(None),
                func.lower(User.email) == normalized,
            )
        )
    )
    for portal_user in q.scalars().all():
        await upsert_membership_row(
            db,
            portal_user_id=portal_user.id,
            tenant_customer_user_id=tenant_customer.id,
            tenant_id=tenant_customer.tenant_id,
        )

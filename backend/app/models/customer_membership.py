"""Links a standalone portal recipient user to tenant-scoped customer User rows."""

from sqlalchemy import Column, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from app.models.base import BaseModel


class CustomerTenantMembership(BaseModel):
    """
    Portal customer (User with tenant_id NULL) can be linked to one or more
    tenant-internal customer User rows sharing the same email. Shipments tied
    to those tenant-customer IDs then appear in their portal dashboard.
    """

    __tablename__ = "customer_tenant_memberships"

    portal_user_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_customer_user_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "portal_user_id",
            "tenant_customer_user_id",
            name="uq_portal_customer_link",
        ),
    )

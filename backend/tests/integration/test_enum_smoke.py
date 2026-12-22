"""Read-only PostgreSQL enum label smoke tests (Phase 4B.1 / Phase 12).

Canonical strategy: PostgreSQL stores lowercase ORM enum `.value` labels.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.models.billing import SubscriptionStatus
from app.models.shipment import ShipmentStatus
from app.models.tenant import BillingPlan
from app.models.user import UserRole

pytestmark = pytest.mark.integration

# Expected labels after Phase 12 normalization (0001 bootstrap + 0012 migration).
BOOTSTRAP_PG_ENUMS: dict[str, frozenset[str]] = {
    "billingplan": frozenset({m.value for m in BillingPlan}),
    "userrole": frozenset({m.value for m in UserRole}),
    "shipmentstatus": frozenset({m.value for m in ShipmentStatus}),
    "subscriptionstatus": frozenset({m.value for m in SubscriptionStatus}),
}

ORM_ENUMS: dict[str, type] = {
    "billingplan": BillingPlan,
    "userrole": UserRole,
    "shipmentstatus": ShipmentStatus,
    "subscriptionstatus": SubscriptionStatus,
}


async def _fetch_pg_enum_labels(conn, type_name: str) -> set[str]:
    result = await conn.execute(
        text(
            """
            SELECT e.enumlabel
            FROM pg_type t
            JOIN pg_enum e ON t.oid = e.enumtypid
            WHERE t.typname = :type_name
            ORDER BY e.enumsortorder
            """
        ),
        {"type_name": type_name},
    )
    return {row[0] for row in result.fetchall()}


@pytest.mark.asyncio
@pytest.mark.parametrize("type_name", sorted(BOOTSTRAP_PG_ENUMS))
async def test_pg_enum_labels_match_bootstrap_snapshot(db_connection, type_name: str):
    """Regression guard: bootstrap test DB enum labels should not change silently."""
    live = await _fetch_pg_enum_labels(db_connection, type_name)
    expected = BOOTSTRAP_PG_ENUMS[type_name]
    assert live, f"PostgreSQL enum {type_name!r} has no labels"
    missing = expected - live
    assert not missing, (
        f"Enum {type_name}: bootstrap labels missing from DB: {sorted(missing)}"
    )
    assert expected <= live


@pytest.mark.asyncio
@pytest.mark.parametrize("type_name", sorted(ORM_ENUMS))
async def test_orm_canonical_values_present_in_pg_enum(db_connection, type_name: str):
    """ORM lowercase values must exist as PostgreSQL enum labels (Phase 12)."""
    live = await _fetch_pg_enum_labels(db_connection, type_name)
    orm_values = {member.value for member in ORM_ENUMS[type_name]}
    missing = orm_values - live
    assert not missing, (
        f"Enum {type_name}: ORM values missing from PostgreSQL: {sorted(missing)}"
    )
    assert orm_values <= live

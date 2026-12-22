"""Read-only PostgreSQL schema smoke tests (Phase 4B.1)."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tests.integration.conftest import ALEMBIC_HEAD, ORM_TABLE_COUNT, REQUIRED_TABLES

pytestmark = pytest.mark.integration

USER_SOCIAL_ACCOUNT_COLUMNS = frozenset(
    {
        "id",
        "created_at",
        "updated_at",
        "user_id",
        "provider",
        "provider_subject",
        "provider_email",
    }
)

TENANT_INDEX_TABLES = (
    "shipments",
    "warehouses",
    "notifications",
    "shipment_change_logs",
    "entity_activity_logs",
)

PHASE11_AUDIT_INDEX_TABLES = ("shipment_change_logs", "entity_activity_logs")


@pytest.mark.asyncio
async def test_alembic_current_is_head(db_connection):
    result = await db_connection.execute(
        text("SELECT version_num FROM alembic_version LIMIT 1")
    )
    current = result.scalar_one_or_none()
    assert current is not None, "alembic_version table is empty — run alembic upgrade head on test DB"
    assert current == ALEMBIC_HEAD, (
        f"Expected Alembic revision {ALEMBIC_HEAD}, got {current!r}. "
        "Run: scripts/setup_test_db.ps1"
    )


@pytest.mark.asyncio
async def test_required_tables_exist(db_connection):
    result = await db_connection.execute(
        text(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            """
        )
    )
    tables = {row[0] for row in result.fetchall()}
    missing = REQUIRED_TABLES - tables
    assert not missing, f"Missing tables: {sorted(missing)}"

    orm_tables = tables - {"alembic_version"}
    assert len(orm_tables) == ORM_TABLE_COUNT, (
        f"Expected {ORM_TABLE_COUNT} ORM tables, found {len(orm_tables)}: {sorted(orm_tables)}"
    )


@pytest.mark.asyncio
async def test_user_social_accounts_schema(db_connection):
    col_result = await db_connection.execute(
        text(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'user_social_accounts'
            """
        )
    )
    columns = {row[0] for row in col_result.fetchall()}
    assert USER_SOCIAL_ACCOUNT_COLUMNS <= columns, (
        f"user_social_accounts missing columns: {sorted(USER_SOCIAL_ACCOUNT_COLUMNS - columns)}"
    )

    idx_result = await db_connection.execute(
        text(
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public' AND tablename = 'user_social_accounts'
            """
        )
    )
    index_names = {row[0] for row in idx_result.fetchall()}
    assert "ix_user_social_accounts_user_id" in index_names
    assert "ix_user_social_accounts_provider" in index_names

    uq_result = await db_connection.execute(
        text(
            """
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'public.user_social_accounts'::regclass AND contype = 'u'
            """
        )
    )
    unique_constraints = {row[0] for row in uq_result.fetchall()}
    assert "uq_social_provider_subject" in unique_constraints

    fk_result = await db_connection.execute(
        text(
            """
            SELECT confdeltype
            FROM pg_constraint
            WHERE conrelid = 'public.user_social_accounts'::regclass
              AND contype = 'f'
              AND conname = 'user_social_accounts_user_id_fkey'
            """
        )
    )
    on_delete = fk_result.scalar_one_or_none()
    assert on_delete in ("c", b"c"), (
        "user_social_accounts.user_id FK should ON DELETE CASCADE"
    )


@pytest.mark.asyncio
async def test_tracking_number_unique_constraint_exists(db_connection):
    result = await db_connection.execute(
        text(
            """
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND tablename = 'shipments'
              AND indexdef ILIKE '%tracking_number%'
            """
        )
    )
    rows = result.fetchall()
    assert rows, "No index on shipments.tracking_number found"
    assert any("UNIQUE" in (row[1] or "").upper() for row in rows), (
        "shipments.tracking_number should have a unique index"
    )


@pytest.mark.asyncio
async def test_tenant_id_indexes_exist_for_core_tables(db_connection):
    for table in TENANT_INDEX_TABLES:
        result = await db_connection.execute(
            text(
                """
                SELECT indexname, indexdef
                FROM pg_indexes
                WHERE schemaname = 'public'
                  AND tablename = :table
                  AND indexdef ILIKE '%tenant_id%'
                """
            ),
            {"table": table},
        )
        rows = result.fetchall()
        assert rows, f"No tenant_id index found on public.{table}"


@pytest.mark.asyncio
async def test_phase11_audit_tables_have_tenant_id_indexes(db_connection):
    for table in PHASE11_AUDIT_INDEX_TABLES:
        result = await db_connection.execute(
            text(
                """
                SELECT indexname, indexdef
                FROM pg_indexes
                WHERE schemaname = 'public'
                  AND tablename = :table
                  AND indexdef ILIKE '%tenant_id%'
                """
            ),
            {"table": table},
        )
        rows = result.fetchall()
        assert rows, f"No tenant_id index found on public.{table}"

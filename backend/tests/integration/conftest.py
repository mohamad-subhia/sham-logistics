"""
Shared fixtures for PostgreSQL integration tests.

Requires TEST_DATABASE_URL pointing at a dedicated test database (e.g. sham_logistics_test).
Never runs write tests against the main dev database unless the name ends with _test.
"""

from __future__ import annotations

import os
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.security import get_password_hash
from app.models.tenant import BillingPlan, Tenant
from app.models.user import User, UserRole

from tests.integration.helpers import auth_headers_for_user
from tests.integration.http_app import create_integration_app

ALEMBIC_HEAD = "0022_storage_upgrade_phase21"

REQUIRED_TABLES = frozenset(
    {
        "alembic_version",
        "audit_logs",
        "entity_activity_logs",
        "file_upload_sessions",
        "file_versions",
        "shipment_change_logs",
        "billing_events",
        "billing_plans",
        "customer_tenant_memberships",
        "dispatch_activity",
        "dispatch_escalations",
        "dispatch_notes",
        "email_verification_tokens",
        "notifications",
        "onboarding_documents",
        "password_reset_tokens",
        "ai_analyses",
        "shipments",
        "shipment_status_history",
        "sales_activity",
        "sales_contact_inquiries",
        "sales_in_app_notifications",
        "sales_lead_notes",
        "sales_leads",
        "stored_files",
        "stripe_webhook_events",
        "subscriptions",
        "tenants",
        "tracking_events",
        "user_sessions",
        "user_social_accounts",
        "users",
        "warehouses",
        "warehouse_tasks",
        "warehouse_transfers",
        "warehouse_activity",
    }
)

ORM_TABLE_COUNT = 35  # excludes alembic_version


def _normalize_pg_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


def _database_name(url: str) -> str:
    parsed = urlparse(_normalize_pg_url(url))
    return (parsed.path or "").lstrip("/").split("?")[0]


def _async_url_from_env() -> str | None:
    return os.environ.get("TEST_DATABASE_URL", "").strip() or None


def _sync_url_from_env() -> str | None:
    explicit = os.environ.get("TEST_DATABASE_URL_SYNC", "").strip()
    if explicit:
        return explicit
    async_url = _async_url_from_env()
    if not async_url:
        return None
    return _normalize_pg_url(async_url)


def _assert_safe_test_database(url: str) -> None:
    db_name = _database_name(url)
    if db_name in ("postgres", "template0", "template1"):
        pytest.fail(f"Refusing integration tests on system database '{db_name}'.")
    if db_name == "sham_logistics":
        allow = os.environ.get("INTEGRATION_TEST_ALLOW_DEV_DB", "").lower() in (
            "1",
            "true",
            "yes",
        )
        if not allow:
            pytest.fail(
                "Refusing integration write tests against dev database 'sham_logistics'. "
                "Create sham_logistics_test and set TEST_DATABASE_URL, or set "
                "INTEGRATION_TEST_ALLOW_DEV_DB=1 for read-only smoke only (not recommended)."
            )
    elif not (db_name.endswith("_test") or db_name == "sham_logistics_test"):
        pytest.fail(
            f"Refusing integration tests against database '{db_name}'. "
            "Use a dedicated test database (name must end with '_test')."
        )


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """Async SQLAlchemy URL for the dedicated test database."""
    url = _async_url_from_env()
    if not url:
        pytest.skip(
            "TEST_DATABASE_URL is not set. "
            "See docs/testing/INTEGRATION_TESTS.md and scripts/setup_test_db.ps1"
        )
    if not url.startswith("postgresql+asyncpg://"):
        pytest.fail(
            "TEST_DATABASE_URL must use postgresql+asyncpg:// driver "
            f"(got: {url.split('://')[0]}://...)"
        )
    _assert_safe_test_database(url)
    return url


@pytest.fixture(scope="session")
def test_database_url_sync(test_database_url: str) -> str:
    return _sync_url_from_env() or _normalize_pg_url(test_database_url)


@pytest.fixture(scope="session", autouse=True)
def _verify_test_database_schema(test_database_url_sync: str) -> None:
    """Fail fast when the test DB is missing or not at Alembic head."""
    from sqlalchemy import create_engine, text

    try:
        engine = create_engine(test_database_url_sync)
        with engine.connect() as conn:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            table_rows = conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                )
            ).fetchall()
        engine.dispose()
    except Exception as exc:
        pytest.fail(
            "Integration test database is unavailable or not migrated.\n"
            f"  URL sync: {test_database_url_sync}\n"
            f"  Error: {exc}\n"
            "  Fix: cd backend && .\\scripts\\setup_test_db.ps1"
        )

    if rev != ALEMBIC_HEAD:
        pytest.fail(
            f"Test database Alembic revision is {rev!r}, expected {ALEMBIC_HEAD!r}. "
            "Run: cd backend && .\\scripts\\setup_test_db.ps1"
        )

    present = {row[0] for row in table_rows}
    missing = REQUIRED_TABLES - present
    if missing:
        pytest.fail(
            f"Test database missing required tables: {sorted(missing)}. "
            "Run: cd backend && .\\scripts\\setup_test_db.ps1"
        )


@pytest.fixture
async def integration_engine(test_database_url: str):
    """Async engine with connectivity check (function-scoped for pytest-asyncio)."""
    engine = create_async_engine(test_database_url, poolclass=NullPool, echo=False)
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_connection(integration_engine, test_database_url: str):
    """Read-only connection for schema/enum smoke tests."""
    async with integration_engine.connect() as conn:
        yield conn


@pytest.fixture
async def db_session(integration_engine):
    """
    Writable AsyncSession that rolls back after each test.

    Uses a connection-level transaction with nested savepoints so service code
    may call commit() without persisting data.
    """
    async with integration_engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(
            bind=conn,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        await conn.begin_nested()

        @event.listens_for(session.sync_session, "after_transaction_end")
        def _restart_savepoint(sess, transaction):  # noqa: ARG001
            if transaction.nested and not transaction._parent.nested:
                conn.sync_connection.begin_nested()

        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()


@pytest.fixture
async def db(db_session: AsyncSession):
    """Alias used by billing integration tests."""
    yield db_session


@pytest.fixture
async def test_tenant(db_session: AsyncSession) -> Tenant:
    tenant = Tenant(
        id=uuid4(),
        name="Integration Test Tenant",
        slug=f"int-test-{uuid4().hex[:12]}",
        plan=BillingPlan.FREE,
        is_active=True,
    )
    db_session.add(tenant)
    await db_session.flush()
    return tenant


@pytest.fixture
async def tenant_id(test_tenant: Tenant):
    return test_tenant.id


@pytest.fixture
async def test_admin_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"admin-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Admin",
        role=UserRole.ORG_ADMIN,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_driver_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"driver-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Driver",
        role=UserRole.DRIVER,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_super_admin_user(db_session: AsyncSession) -> User:
    user = User(
        email=f"superadmin-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Super Admin",
        role=UserRole.SUPER_ADMIN,
        tenant_id=None,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_warehouse_staff_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"whstaff-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Warehouse Staff",
        role=UserRole.WAREHOUSE_STAFF,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_customer_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"customer-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Customer",
        role=UserRole.CUSTOMER,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_dispatcher_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"dispatcher-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Dispatcher",
        role=UserRole.DISPATCHER,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_dispatch_manager_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"dispatchmgr-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Dispatch Manager",
        role=UserRole.DISPATCH_MANAGER,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_sales_agent_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"salesagent-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Sales Agent",
        role=UserRole.SALES_AGENT,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def test_sales_manager_user(db_session: AsyncSession, test_tenant: Tenant) -> User:
    user = User(
        email=f"salesmgr-{uuid4().hex[:8]}@example.com",
        hashed_password=get_password_hash("integration-test-password"),
        full_name="Integration Sales Manager",
        role=UserRole.SALES_MANAGER,
        tenant_id=test_tenant.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def integration_app(db_session: AsyncSession, monkeypatch):
    """FastAPI app with get_db overridden to the rollback-safe test session."""
    from unittest.mock import AsyncMock

    from app.core.database import get_db

    async def override_get_db():
        yield db_session

    async def noop_publish(*_args, **_kwargs):
        return None

    monkeypatch.setattr(
        "app.services.shipment_service.ws_manager.publish_event",
        noop_publish,
    )
    monkeypatch.setattr(
        "app.api.shipments.notify_shipment_created_contacts",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.services.tracking_service.ws_manager.publish_event",
        noop_publish,
    )
    monkeypatch.setattr(
        "app.services.dispatch_operations_service.ws_manager.publish_event",
        noop_publish,
    )
    monkeypatch.setattr(
        "app.services.sales_crm_service.ws_manager.publish_event",
        noop_publish,
    )
    monkeypatch.setattr(
        "app.api.tracking.try_notify_customer_location_update",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        "app.api.admin.ws_manager.get_connection_stats",
        lambda: {
            "total_connections": 0,
            "total_tenants": 0,
            "total_shipments_subscribed": 0,
            "tenants": {},
        },
    )

    app = create_integration_app()
    app.dependency_overrides[get_db] = override_get_db
    yield app
    app.dependency_overrides.clear()


@pytest.fixture
async def integration_client(integration_app):
    """httpx AsyncClient against the integration app (no lifespan / create_all)."""
    from httpx import ASGITransport, AsyncClient

    transport = ASGITransport(app=integration_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


@pytest.fixture
def auth_headers(test_admin_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_admin_user)


@pytest.fixture
def admin_headers(test_admin_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_admin_user)


@pytest.fixture
def driver_headers(test_driver_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_driver_user)


@pytest.fixture
def customer_headers(test_customer_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_customer_user)


@pytest.fixture
def warehouse_staff_headers(test_warehouse_staff_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_warehouse_staff_user)


@pytest.fixture
def dispatcher_headers(test_dispatcher_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_dispatcher_user)


@pytest.fixture
def dispatch_manager_headers(test_dispatch_manager_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_dispatch_manager_user)


@pytest.fixture
def sales_agent_headers(test_sales_agent_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_sales_agent_user)


@pytest.fixture
def sales_manager_headers(test_sales_manager_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_sales_manager_user)


@pytest.fixture
def super_admin_headers(test_super_admin_user: User) -> dict[str, str]:
    return auth_headers_for_user(test_super_admin_user)

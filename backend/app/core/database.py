from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event
from app.core.config import settings


def _sql_echo_enabled() -> bool:
    if settings.DATABASE_ECHO is not None:
        return settings.DATABASE_ECHO
    return settings.ENVIRONMENT == "development"


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=_sql_echo_enabled(),
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_pre_ping=True,
    pool_recycle=settings.DB_POOL_RECYCLE_SECONDS,
    pool_timeout=settings.DB_POOL_TIMEOUT_SECONDS,
    echo_pool=_sql_echo_enabled(),
)

_pool_metrics = {
    "checkouts": 0,
    "checkins": 0,
    "connects": 0,
    "disconnects": 0,
}


@event.listens_for(engine.sync_engine.pool, "checkout")
def _on_checkout(*_args):
    _pool_metrics["checkouts"] += 1


@event.listens_for(engine.sync_engine.pool, "checkin")
def _on_checkin(*_args):
    _pool_metrics["checkins"] += 1


@event.listens_for(engine.sync_engine.pool, "connect")
def _on_connect(*_args):
    _pool_metrics["connects"] += 1


@event.listens_for(engine.sync_engine.pool, "close")
def _on_disconnect(*_args):
    _pool_metrics["disconnects"] += 1

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


async def get_db() -> AsyncSession:
    """Dependency to get database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def get_pool_metrics() -> dict:
    status = engine.sync_engine.pool.status()
    return {"status": status, **_pool_metrics}

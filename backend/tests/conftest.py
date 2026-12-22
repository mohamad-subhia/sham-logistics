"""Root pytest hooks — auto-configure integration test database URLs."""

from __future__ import annotations

import os
from pathlib import Path


def _backend_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _load_dotenv() -> None:
    env_file = _backend_root() / ".env"
    if not env_file.is_file():
        return
    try:
        from dotenv import load_dotenv

        load_dotenv(env_file, override=False)
    except ImportError:
        pass


def _pg_defaults() -> tuple[str, str, str, str, str]:
    host = os.environ.get("POSTGRES_HOST", "localhost")
    port = os.environ.get("POSTGRES_PORT", "5432")
    user = os.environ.get("POSTGRES_USER", "postgres")
    password = os.environ.get("POSTGRES_PASSWORD", "postgres")
    db_name = os.environ.get("TEST_DB_NAME", "sham_logistics_test")
    return host, port, user, password, db_name


def _ensure_test_database_env() -> None:
    if os.environ.get("TEST_DATABASE_URL", "").strip():
        return
    host, port, user, password, db_name = _pg_defaults()
    os.environ["TEST_DATABASE_URL"] = (
        f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{db_name}"
    )


def _ensure_test_database_sync_env() -> None:
    if os.environ.get("TEST_DATABASE_URL_SYNC", "").strip():
        return
    host, port, user, password, db_name = _pg_defaults()
    os.environ["TEST_DATABASE_URL_SYNC"] = (
        f"postgresql://{user}:{password}@{host}:{port}/{db_name}"
    )


def pytest_configure(config) -> None:  # noqa: ARG001
    _load_dotenv()
    _ensure_test_database_env()
    _ensure_test_database_sync_env()

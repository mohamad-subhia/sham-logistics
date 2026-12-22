"""Create sham_logistics_test database if missing (used by setup_test_db scripts)."""

from __future__ import annotations

import os
import sys

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT


def main() -> int:
    test_db = os.environ.get("TEST_DB_NAME", "sham_logistics_test")
    if not test_db.endswith("_test"):
        print(f"Refusing to create database '{test_db}' — name must end with '_test'.", file=sys.stderr)
        return 1

    host = os.environ.get("POSTGRES_HOST", "localhost")
    port = os.environ.get("POSTGRES_PORT", "5432")
    user = os.environ.get("POSTGRES_USER", "postgres")
    password = os.environ.get("POSTGRES_PASSWORD", "postgres")

    admin_url = f"postgresql://{user}:{password}@{host}:{port}/postgres"
    conn = psycopg2.connect(admin_url)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_db,))
        if cur.fetchone():
            print(f"Database {test_db} already exists")
        else:
            cur.execute(f'CREATE DATABASE "{test_db}"')
            print(f"Created database {test_db}")
        cur.close()
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

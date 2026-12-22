"""Bootstrap test database schema via Alembic only (schema discipline lock).

Required flow:
  1. DROP SCHEMA public CASCADE; CREATE SCHEMA public;
  2. alembic upgrade head
  3. run tests

Never use ORM create_all or stamp shortcuts — Alembic is the sole source of truth.
"""

from __future__ import annotations

import os
import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ALEMBIC_HEAD = "0022_storage_upgrade_phase21"


def main() -> int:
    sync_url = os.environ.get("TEST_DATABASE_URL_SYNC", "").strip()
    if not sync_url:
        print("Set TEST_DATABASE_URL_SYNC", file=sys.stderr)
        return 1

    db_name = sync_url.rsplit("/", 1)[-1].split("?")[0]
    if not db_name.endswith("_test"):
        print(f"Refusing to migrate non-test database: {db_name}", file=sys.stderr)
        return 1

    # File lives at backend/scripts/migrations; backend root is 3 levels up.
    backend_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    cfg = Config(os.path.join(backend_root, "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", sync_url)

    engine = create_engine(sync_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        print(f"Resetting schema on {db_name} (DROP SCHEMA public CASCADE)...")
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
        conn.execute(text("GRANT ALL ON SCHEMA public TO public"))
        conn.execute(text("GRANT ALL ON SCHEMA public TO postgres"))

    print(f"Applying Alembic migrations to head ({ALEMBIC_HEAD})...")
    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        table_count = conn.execute(
            text(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            )
        ).scalar()
        dup = conn.execute(
            text(
                "SELECT indexname FROM pg_indexes "
                "WHERE schemaname = 'public' AND tablename = 'audit_logs' "
                "AND indexname = 'ix_audit_logs_user_id'"
            )
        ).fetchone()

    engine.dispose()

    if rev != ALEMBIC_HEAD:
        print(f"ERROR: expected Alembic {ALEMBIC_HEAD}, got {rev}", file=sys.stderr)
        return 1
    if dup:
        print("ERROR: obsolete ix_audit_logs_user_id still present", file=sys.stderr)
        return 1

    print(
        f"Test database ready at Alembic {ALEMBIC_HEAD} "
        f"({table_count} tables, no duplicate audit index)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

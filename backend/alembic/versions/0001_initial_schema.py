"""Initial schema — explicit Alembic baseline (seven core tables).

Revision ID: 0001
Revises:
Create Date: 2026-04-17

Schema changes after this revision are applied incrementally in 0002–0015.
Alembic is the sole source of truth; ORM metadata is never used for DDL.
"""

import importlib.util
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _baseline_module():
    path = Path(__file__).resolve().parents[1] / "baseline_0001.py"
    spec = importlib.util.spec_from_file_location("app_baseline_0001", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load baseline module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def upgrade() -> None:
    _baseline_module().create_initial_schema(op)


def downgrade() -> None:
    _baseline_module().drop_initial_schema(op)

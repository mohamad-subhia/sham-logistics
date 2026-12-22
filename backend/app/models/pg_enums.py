"""PostgreSQL enum helpers — canonical lowercase storage (Phase 12)."""

from __future__ import annotations

import enum
from typing import Type

from sqlalchemy import Enum


def lowercase_pg_enum(enum_cls: Type[enum.Enum], name: str) -> Enum:
    """SQLAlchemy Enum that persists Python enum `.value` (lowercase) in PostgreSQL."""
    return Enum(
        enum_cls,
        name=name,
        values_callable=lambda members: [m.value for m in members],
        native_enum=True,
        create_type=False,
    )

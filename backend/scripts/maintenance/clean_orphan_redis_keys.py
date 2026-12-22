"""Remove Redis cost/quota/trace keys tied to unknown or malformed tenant IDs."""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

BACKEND_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.database import AsyncSessionLocal  # noqa: E402
from app.core.redis import RedisManager  # noqa: E402
from app.models.tenant import Tenant  # noqa: E402

_TENANT_UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)

_PATTERNS = (
    "budget:*",
    "quota:*",
    "cost:trace:*",
    "cost:calls:*",
)


def _normalize_tenant_id(raw: str | None) -> str | None:
    if not raw or raw.strip().lower() == "global":
        return None
    candidate = raw.strip()
    try:
        return str(UUID(candidate))
    except Exception:
        match = _TENANT_UUID_RE.search(candidate)
        if not match:
            return None
        try:
            return str(UUID(match.group(0)))
        except Exception:
            return None


def _tenant_id_from_key(key: str) -> str | None:
    lowered = key.lower()
    if ":global:" in lowered or lowered.startswith("budget:global:"):
        return None
    match = _TENANT_UUID_RE.search(key)
    if not match:
        return None
    return _normalize_tenant_id(match.group(0))


def _should_delete(key: str, known_tenant_ids: set[str]) -> bool:
    tid = _tenant_id_from_key(key)
    if tid is None:
        # Malformed tenant segment (not global aggregate keys).
        if key.startswith(("budget:", "quota:", "cost:trace:", "cost:calls:")):
            return "global" not in key.split(":")[:3]
        return False
    return tid not in known_tenant_ids


async def run(*, apply: bool, verbose: bool) -> int:
    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(Tenant.id))).all()
    known = {str(row[0]) for row in rows}

    redis = await RedisManager.get_instance()
    candidates: list[str] = []
    for pattern in _PATTERNS:
        for key in await redis.keys(pattern):
            key_s = key.decode() if isinstance(key, bytes) else str(key)
            if _should_delete(key_s, known):
                candidates.append(key_s)

    candidates = sorted(set(candidates))
    print(f"Known tenants in DB: {len(known)}")
    print(f"Orphan / invalid Redis keys: {len(candidates)}")

    if verbose or not apply:
        for key in candidates[:50]:
            print(f"  - {key}")
        if len(candidates) > 50:
            print(f"  ... and {len(candidates) - 50} more")

    if apply and candidates:
        deleted = int(await redis.delete(*candidates))
        print(f"Deleted keys: {deleted}")
    elif not apply:
        print("Dry run only. Re-run with --apply to delete.")

    await RedisManager.close()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Delete orphan keys (default is dry-run).",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(apply=args.apply, verbose=args.verbose)))


if __name__ == "__main__":
    main()

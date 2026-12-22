#!/usr/bin/env python3
"""Upload frontend/public/{videos,logo,images} to R2 under assets/ prefix.

Usage (from repo root, with .env configured):
  python scripts/upload-public-assets-to-r2.py

Requires: boto3, R2_* env vars in .env (including R2_SECRET_ACCESS_KEY).
"""

from __future__ import annotations

import mimetypes
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PUBLIC = REPO_ROOT / "frontend" / "public"
CACHE = "public, max-age=31536000, immutable"


def load_dotenv() -> None:
    env_path = REPO_ROOT / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        os.environ.setdefault(k.strip(), v.strip())


def main() -> int:
    load_dotenv()
    try:
        import boto3
    except ImportError:
        print("Install boto3: pip install boto3", file=sys.stderr)
        return 1

    key_id = os.environ.get("R2_ACCESS_KEY_ID", "")
    secret = os.environ.get("R2_SECRET_ACCESS_KEY", "")
    bucket = os.environ.get("R2_BUCKET", "sham-logistics-assets")
    endpoint = os.environ.get("R2_ENDPOINT", "")
    if not all([key_id, secret, endpoint]):
        print("Set R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_ENDPOINT in .env", file=sys.stderr)
        return 1

    client = boto3.client(
        "s3",
        endpoint_url=endpoint.rstrip("/"),
        aws_access_key_id=key_id,
        aws_secret_access_key=secret,
        region_name=os.environ.get("R2_REGION", "auto"),
    )

    folders = ("videos", "logo", "images")
    uploaded = 0
    for folder in folders:
        base = PUBLIC / folder
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(PUBLIC).as_posix()
            r2_key = f"assets/{rel}"
            ctype, _ = mimetypes.guess_type(path.name)
            client.put_object(
                Bucket=bucket,
                Key=r2_key,
                Body=path.read_bytes(),
                ContentType=ctype or "application/octet-stream",
                CacheControl=CACHE,
            )
            print(f"OK  s3://{bucket}/{r2_key}")
            uploaded += 1

    cdn = os.environ.get("R2_PUBLIC_CDN_BASE_URL", "").strip()
    print(f"\nUploaded {uploaded} files.")
    if cdn:
        print(f"Set in frontend/.env.local:\n  NEXT_PUBLIC_ASSETS_CDN_URL={cdn.rstrip('/')}")
    else:
        print(
            "Enable R2 public access, copy the r2.dev URL, then set:\n"
            "  R2_PUBLIC_CDN_BASE_URL=https://pub-xxxx.r2.dev\n"
            "  NEXT_PUBLIC_ASSETS_CDN_URL=<same URL>"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

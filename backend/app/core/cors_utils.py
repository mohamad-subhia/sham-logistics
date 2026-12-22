"""Shared CORS header helpers for responses that bypass CORSMiddleware."""

from __future__ import annotations

import re

from starlette.requests import Request

from app.core.config import settings


def cors_headers_for_request(request: Request) -> dict[str, str]:
    """Return ACAO headers when the request Origin is allowed."""
    origin = request.headers.get("origin")
    if not origin:
        return {}

    allowed = origin in settings.cors_origins_list
    if not allowed and settings.cors_allow_origin_regex:
        allowed = bool(re.fullmatch(settings.cors_allow_origin_regex, origin))
    if not allowed:
        return {}

    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Vary": "Origin",
    }

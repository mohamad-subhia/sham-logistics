from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from typing import Callable
import re
import time
import logging
from app.core.redis import get_redis
from app.core.config import settings

logger = logging.getLogger(__name__)

# In-memory rate limiting fallback (for when Redis is unavailable)
_in_memory_rate_limits: dict = {}


class CORSEnsureResponseMiddleware:
    """
    Outermost ASGI layer: ensure Access-Control-Allow-Origin is present on HTTP
    responses when the request Origin is allowed.

    BaseHTTPMiddleware-based layers can bypass the wrapped ``send`` path that
    CORSMiddleware relies on; this keeps cross-origin XHR/fetch (including many
    error responses) working without changing route logic.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        allow_origins: list[str],
        allow_origin_regex: str | None,
        allow_credentials: bool,
    ) -> None:
        self.app = app
        self._allow = frozenset(allow_origins)
        self._regex = re.compile(allow_origin_regex) if allow_origin_regex else None
        self._allow_credentials = allow_credentials

    def _origin_allowed(self, origin: str | None) -> bool:
        if not origin:
            return False
        if origin in self._allow:
            return True
        if self._regex is not None and self._regex.fullmatch(origin):
            return True
        return False

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        origin = headers.get("origin")
        allowed = self._origin_allowed(origin)

        async def send_wrapper(message: Message) -> None:
            if (
                allowed
                and message["type"] == "http.response.start"
                and origin is not None
            ):
                h = MutableHeaders(scope=message)
                if not h.get("access-control-allow-origin"):
                    h["Access-Control-Allow-Origin"] = origin
                    h.add_vary_header("Origin")
                if self._allow_credentials and not h.get(
                    "access-control-allow-credentials"
                ):
                    h["Access-Control-Allow-Credentials"] = "true"
            await send(message)

        await self.app(scope, receive, send_wrapper)


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware to extract and validate tenant context from request headers or JWT.
    Stores tenant ID in request state for downstream use.
    """

    async def dispatch(self, request: Request, call_next: Callable):
        """
        Extract tenant ID from X-Tenant-ID header and store in request state.

        Args:
            request: FastAPI request object
            call_next: Next middleware/endpoint in chain

        Returns:
            Response from next handler
        """
        # Extract tenant ID from custom header
        tenant_id = request.headers.get("X-Tenant-ID")

        # Store in request state
        request.state.tenant_id = tenant_id

        # Add tenant ID to response headers for tracking
        response = await call_next(request)

        if tenant_id:
            response.headers["X-Tenant-ID"] = tenant_id

        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware for request rate limiting using Redis with in-memory fallback.
    Rate limits per tenant+IP combination configurable via settings.
    """

    # Endpoints to skip rate limiting
    SKIP_PATHS = {"/health", "/live", "/ready", "/metrics", "/docs", "/redoc", "/openapi.json"}

    # Stricter per-path limits: (max_requests, window_seconds)
    PATH_LIMITS: dict[str, tuple[int, int]] = {
        "/api/v1/auth/login": (15, 60),
        "/api/v1/auth/forgot-password": (5, 3600),
        "/api/v1/auth/reset-password": (10, 3600),
        "/api/v1/auth/oauth/": (20, 60),
        "/api/v1/public/tracking": (30, 60),
    }

    def _path_limit(self, path: str) -> tuple[int, int] | None:
        for prefix, lim in self.PATH_LIMITS.items():
            if path.startswith(prefix) or path == prefix.rstrip("/"):
                return lim
        if "/oauth/" in path and path.startswith("/api/v1/auth"):
            return self.PATH_LIMITS["/api/v1/auth/oauth/"]
        return None

    async def dispatch(self, request: Request, call_next: Callable):
        """
        Apply rate limiting to request based on tenant+IP.

        Args:
            request: FastAPI request object
            call_next: Next middleware/endpoint in chain

        Returns:
            429 if rate limited, otherwise response from next handler
        """
        # Skip rate limiting for exempted paths
        if request.url.path in self.SKIP_PATHS:
            return await call_next(request)

        # Get client IP
        client_ip = request.client.host if request.client else "unknown"
        tenant_id = getattr(request.state, "tenant_id", "anonymous")

        path_limit = self._path_limit(request.url.path)
        if path_limit:
            limit, window_seconds = path_limit
            rate_limit_key = f"rate_limit:path:{request.url.path}:{client_ip}"
        else:
            limit = settings.RATE_LIMIT_PER_MINUTE
            window_seconds = 60
            rate_limit_key = f"rate_limit:{tenant_id}:{client_ip}"

        try:
            # Try Redis first
            redis = await get_redis()
            current_count = await redis.incr(rate_limit_key)

            if current_count == 1:
                # Set expiry on first request in window
                await redis.expire(rate_limit_key, window_seconds)

            # Check if rate limit exceeded
            if current_count > limit:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"Rate limit exceeded. Max {limit} requests per minute.",
                        "retry_after": window_seconds,
                    },
                )
        except Exception as e:
            # Fallback to in-memory rate limiting if Redis unavailable
            logger.warning(f"Redis rate limiting unavailable, using in-memory fallback: {str(e)}")

            current_time = time.time()

            # Clean up old entries
            expired_keys = [
                k for k, (count, timestamp) in _in_memory_rate_limits.items()
                if current_time - timestamp > window_seconds
            ]
            for key in expired_keys:
                del _in_memory_rate_limits[key]

            # Check current count
            if rate_limit_key in _in_memory_rate_limits:
                count, timestamp = _in_memory_rate_limits[rate_limit_key]
                if current_time - timestamp < window_seconds:
                    count += 1
                else:
                    count = 1
                    timestamp = current_time
            else:
                count = 1
                timestamp = current_time

            _in_memory_rate_limits[rate_limit_key] = (count, timestamp)

            if count > limit:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"Rate limit exceeded. Max {limit} requests per minute.",
                        "retry_after": window_seconds,
                    },
                )

        response = await call_next(request)
        return response


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """
    Middleware to measure and log request processing time.
    Adds X-Process-Time header to response.
    """

    async def dispatch(self, request: Request, call_next: Callable):
        """
        Measure request processing time and add to response headers.

        Args:
            request: FastAPI request object
            call_next: Next middleware/endpoint in chain

        Returns:
            Response with X-Process-Time header added
        """
        start_time = time.time()

        try:
            response = await call_next(request)
        except Exception as e:
            # Log processing time even for errors
            process_time = time.time() - start_time
            logger.error(f"Request error after {process_time:.3f}s: {str(e)}")
            raise

        process_time = time.time() - start_time
        response.headers["X-Process-Time"] = f"{process_time:.3f}"

        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add security headers to all responses.
    Includes HSTS, CSP, X-Frame-Options, etc.
    """

    SECURITY_HEADERS = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    }

    DOCS_PATHS = {"/docs", "/redoc", "/openapi.json"}
    DOCS_CSP = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "img-src 'self' data: https:; "
        "font-src 'self' https://cdn.jsdelivr.net data:"
    )

    async def dispatch(self, request: Request, call_next: Callable):
        """
        Add security headers to response.

        Args:
            request: FastAPI request object
            call_next: Next middleware/endpoint in chain

        Returns:
            Response with security headers added
        """
        response = await call_next(request)

        path = request.url.path.rstrip("/") or "/"
        for header_name, header_value in self.SECURITY_HEADERS.items():
            if header_name == "Content-Security-Policy" and path in self.DOCS_PATHS:
                response.headers[header_name] = self.DOCS_CSP
            else:
                response.headers[header_name] = header_value

        return response

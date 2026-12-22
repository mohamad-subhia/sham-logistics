import logging
from pathlib import Path
from typing import List, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings.sources import PydanticBaseSettingsSource


def _dotenv_paths() -> tuple[str, ...]:
    """Prefer repo-root .env then backend/.env (later wins on duplicate keys).

    cwd is usually ``backend/`` during local ``uvicorn``; root ``.env`` would be skipped
    without this. Inside Docker Compose, ``env_file`` injects vars and these paths are
    often absent — environment variables still apply.

    Docker: only ``./backend`` is mounted at ``/app``, so resolving ``parents[2].parent``
    is not the repo root. Compose mounts the host ``.env`` at ``/host-env/.env`` so we
    can still load Mailpit/Gmail/Twilio flags from the same file you edit on the host.
    """
    backend_dir = Path(__file__).resolve().parents[2]
    repo_root = backend_dir.parent
    paths: list[Path] = []
    docker_host_env = Path("/host-env/.env")
    if docker_host_env.is_file():
        paths.append(docker_host_env)
    paths.extend([repo_root / ".env", backend_dir / ".env"])
    return tuple(str(p.resolve()) for p in paths if p.is_file())


def _prime_environ_from_dotenv() -> None:
    """On the dev host, push ``.env`` into ``os.environ`` so it wins over stale OS/IDE vars.

    Pydantic merges env before dotenv by default; we also reorder sources, but a direct
    ``load_dotenv(..., override=True)`` is the most reliable fix on Windows.

    Skipped in Docker: we must not overwrite ``DATABASE_URL`` / ``REDIS_URL`` that
    Compose sets from ``environment:``.
    """
    if Path("/.dockerenv").is_file():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for path in _dotenv_paths():
        load_dotenv(path, override=True, encoding="utf-8")


_env = _dotenv_paths()
_model_config_kw: dict = {"case_sensitive": True, "extra": "ignore"}
if _env:
    _model_config_kw["env_file"] = _env
    _model_config_kw["env_file_encoding"] = "utf-8"

model_cfg = SettingsConfigDict(**_model_config_kw)

logger = logging.getLogger(__name__)

# Browser dev servers commonly use either host alias; both must be allowed explicitly
# when allow_credentials=True (wildcard origins are invalid with credentials).
_DEV_BROWSER_ORIGINS: tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


class Settings(BaseSettings):
    model_config = model_cfg

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Control whether ``.env`` beats ``os.environ``.

        Default pydantic-settings order lets **environment variables override dotenv**.
        Stale ``EMAIL_ENABLED=false`` in Windows/IDE user env then hides your repo ``.env``.

        Inside Docker, ``DATABASE_URL`` etc. must come from Compose (env), not the host
        ``.env`` (localhost), so we keep the default order when ``/.dockerenv`` exists.
        """
        default = (
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
        )
        if Path("/.dockerenv").is_file():
            return default
        # Host dev: dotenv overrides stray OS env for the same keys
        return (
            init_settings,
            dotenv_settings,
            env_settings,
            file_secret_settings,
        )

    APP_NAME: str = "Sham Logistics"
    APP_VERSION: str = "1.0.0"
    #: Use ``production`` for live deployments (enables stricter production safety checks).
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/sham_logistics"
    DATABASE_URL_SYNC: str = "postgresql://postgres:postgres@localhost:5432/sham_logistics"
    #: When unset: echo SQL only in ``ENVIRONMENT == development``. Set ``false`` to silence SQL logs while staying in dev.
    DATABASE_ECHO: Optional[bool] = None

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_MAX_CONNECTIONS: int = 100
    REDIS_CACHE_DEFAULT_TTL_SECONDS: int = 120
    REDIS_CACHE_VERSION: str = "v1"

    # Auth
    SECRET_KEY: str = "super-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OAuth — secrets stay server-side only (never NEXT_PUBLIC_*)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = ""

    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_REDIRECT_URI: str = ""

    FACEBOOK_CLIENT_ID: str = ""
    FACEBOOK_CLIENT_SECRET: str = ""
    FACEBOOK_REDIRECT_URI: str = ""

    X_CLIENT_ID: str = ""
    X_CLIENT_SECRET: str = ""
    X_REDIRECT_URI: str = ""

    #: Minutes OAuth state JWT remains valid
    OAUTH_STATE_EXPIRE_MINUTES: int = 10
    #: Seconds one-time frontend exchange ticket remains valid
    OAUTH_EXCHANGE_EXPIRE_SECONDS: int = 90

    # CORS (comma-separated origins; no "*" — incompatible with credentials in CORSMiddleware)
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    #: Public URL of the web app (Stripe Checkout success/cancel redirects, emails). No trailing slash.
    PUBLIC_FRONTEND_URL: str = "http://localhost:3000"
    #: Public URL of this API (tenant logo URLs in emails). No trailing slash.
    PUBLIC_BACKEND_URL: str = "http://localhost:8000"

    # Stripe
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""

    # Mapbox
    MAPBOX_TOKEN: str = ""

    # Email (SMTP) — set EMAIL_ENABLED=true and SMTP_* to send tracking / notifications
    EMAIL_ENABLED: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    #: STARTTLS after connect (e.g. port 587). Ignored when ``SMTP_USE_SSL`` is true.
    SMTP_USE_TLS: bool = True
    #: Implicit TLS from first byte (SMTPS), e.g. Mailjet/port 465. Mutually exclusive with STARTTLS in ``send``.
    SMTP_USE_SSL: bool = False
    EMAIL_FROM: str = ""
    EMAIL_FROM_NAME: str = "Sham Logistics"

    # WhatsApp via Twilio — set WHATSAPP_ENABLED=true and TWILIO_*
    WHATSAPP_ENABLED: bool = False
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    #: E.164 sender approved in Twilio for WhatsApp, e.g. whatsapp:+14155238886
    TWILIO_WHATSAPP_FROM: str = ""

    # SMS via Twilio (same account; regular SMS-capable number)
    SMS_ENABLED: bool = False
    TWILIO_SMS_FROM: str = ""

    #: Minimum minutes between automated location emails/SMS to the same customer
    CUSTOMER_LOCATION_NOTIFY_INTERVAL_MINUTES: int = 15

    #: In ``development`` only: treat outgoing WhatsApp/SMS as delivered (logged, no Twilio).
    #: Turn off when using real TWILIO_* + WHATSAPP_ENABLED / SMS_ENABLED.
    NOTIFICATION_MOBILE_DEV_MOCK: bool = False

    # Feature flags
    ENABLE_AI_PREDICTIONS: bool = True
    ENABLE_REAL_TIME_TRACKING: bool = True
    ENABLE_BILLING: bool = True
    AI_PROVIDER_ORDER: str = "openai,anthropic,gemini,local"
    AI_DEFAULT_PROVIDER: str = "local"
    AI_ANALYSIS_TIMEOUT_SECONDS: int = 20
    AI_CACHE_TTL_SECONDS: int = 300
    AI_RATE_LIMIT_PER_MINUTE: int = 120

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4.1-mini"
    OPENAI_INPUT_COST_PER_1K: float = 0.0005
    OPENAI_OUTPUT_COST_PER_1K: float = 0.0015
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-latest"
    ANTHROPIC_INPUT_COST_PER_1K: float = 0.003
    ANTHROPIC_OUTPUT_COST_PER_1K: float = 0.015
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-pro"
    GEMINI_INPUT_COST_PER_1K: float = 0.00125
    GEMINI_OUTPUT_COST_PER_1K: float = 0.005
    GOOGLE_MAPS_API_KEY: str = ""
    OPENWEATHER_API_KEY: str = ""
    EXTERNAL_SIGNALS_TIMEOUT_SECONDS: float = 8.0
    EXTERNAL_SIGNALS_MAX_RETRIES: int = 3
    EXTERNAL_SIGNALS_BASE_DELAY_SECONDS: float = 0.4
    EXTERNAL_SIGNALS_MAX_CONCURRENCY: int = 25
    EXTERNAL_SIGNALS_COST_SAVER_MODE: bool = True
    EXTERNAL_SIGNALS_MIN_CALL_INTERVAL_SECONDS: float = 0.5
    EXTERNAL_SIGNALS_ROUTE_CACHE_TTL_SECONDS: int = 900
    EXTERNAL_SIGNALS_GEOCODE_CACHE_TTL_SECONDS: int = 86400
    EXTERNAL_SIGNALS_SEARCH_CACHE_TTL_SECONDS: int = 600
    EXTERNAL_SIGNALS_STALE_FALLBACK_TTL_SECONDS: int = 604800
    TENANT_AI_BUDGET_FAILSAFE_RATIO: float = 0.85
    GLOBAL_EXTERNAL_DAILY_BUDGET_EUR: float = 5.0
    GLOBAL_EXTERNAL_COST_WARN_RATIO: float = 0.8
    GLOBAL_EXTERNAL_COST_BLOCK_RATIO: float = 1.0
    AI_SIGNALS_REFRESH_ENABLED: bool = True
    AI_SIGNALS_REFRESH_INTERVAL_SECONDS: int = 300
    AI_SIGNALS_REFRESH_BATCH_SIZE: int = 100
    TENANT_ROUTE_REQUESTS_PER_MINUTE_LIMIT: int = 50
    TENANT_GEOCODING_REQUESTS_PER_DAY_LIMIT: int = 3000
    TENANT_ROUTE_REQUESTS_PER_DAY_LIMIT: int = 5000
    TENANT_DAILY_AI_BUDGET_USD: float = 25.0

    # Rate limiting
    RATE_LIMIT_PER_MINUTE: int = 60

    # DB pool tuning
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT_SECONDS: int = 30
    DB_POOL_RECYCLE_SECONDS: int = 3600
    DB_CONNECT_RETRIES: int = 12
    DB_CONNECT_BASE_DELAY_SECONDS: float = 1.0
    DB_CONNECT_MAX_DELAY_SECONDS: float = 10.0

    # Async task processing (Celery)
    ENABLE_ASYNC_TASKS: bool = False
    CELERY_BROKER_URL: Optional[str] = None
    CELERY_RESULT_BACKEND: Optional[str] = None

    # Cloudflare R2 (S3-compatible object storage)
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET: str = "sham-logistics-assets"
    R2_ENDPOINT: str = ""
    R2_REGION: str = "auto"
    #: Public CDN base (custom domain or r2.dev). No trailing slash. Falls back to API CDN proxy.
    R2_PUBLIC_CDN_BASE_URL: str = ""
    R2_SIGNED_URL_EXPIRY_SECONDS: int = 600
    R2_SIGNED_URL_MIN_EXPIRY_SECONDS: int = 300
    R2_SIGNED_URL_MAX_EXPIRY_SECONDS: int = 900
    R2_DIRECT_UPLOAD_EXPIRY_SECONDS: int = 900
    R2_CACHE_CONTROL_IMMUTABLE: str = "public, max-age=31536000, immutable"
    R2_CACHE_CONTROL_PRIVATE: str = "private, max-age=0, no-store"
    #: Prefer direct browser uploads when R2 is configured.
    R2_ENABLE_DIRECT_UPLOAD: bool = True

    # Logging
    LOG_LEVEL: str = "INFO"

    @property
    def cors_origins_list(self) -> List[str]:
        raw = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        has_wildcard = any(o == "*" for o in raw)
        parsed = [o for o in raw if o != "*"]
        if has_wildcard:
            logger.warning(
                "CORS_ORIGINS contained '*' — unsupported with allow_credentials=True; "
                "use explicit origins (e.g. http://localhost:3000)."
            )
        # Treat common local env names like "dev"/"local" as development for CORS merges
        if self.ENVIRONMENT.lower() in ("development", "dev", "local"):
            merged: list[str] = []
            seen: set[str] = set()
            for o in parsed + list(_DEV_BROWSER_ORIGINS):
                if o not in seen:
                    seen.add(o)
                    merged.append(o)
            return merged
        if not parsed and not has_wildcard:
            logger.warning(
                "CORS_ORIGINS is empty — browsers will not receive Access-Control-Allow-Origin."
            )
        return parsed

    @property
    def cors_allow_origin_regex(self) -> str | None:
        """Extra dev-only match for common local frontends (explicit list is still primary)."""
        if self.ENVIRONMENT.lower() in ("production", "prod"):
            return None
        if self.ENVIRONMENT.lower() in ("development", "dev", "local"):
            return r"^http://(localhost|127\.0\.0\.1):3000$"
        return None

    @property
    def smtp_host(self) -> str:
        """SMTP host; inside Docker, ``localhost`` is rewritten to ``mailpit``."""
        host = (self.SMTP_HOST or "").strip()
        if Path("/.dockerenv").is_file() and host.lower() in ("localhost", "127.0.0.1", ""):
            return "mailpit"
        return host


_prime_environ_from_dotenv()
settings = Settings()

from __future__ import annotations

try:
    from celery import Celery
    from celery.schedules import schedule
except Exception:  # pragma: no cover
    class _DummyCelery:
        def __init__(self, *args, **kwargs):
            self.conf = type("Conf", (), {"update": lambda self, **kw: None})()

        def task(self, *args, **kwargs):
            def decorator(fn):
                fn.run = fn
                return fn

            return decorator

    def schedule(value):  # type: ignore
        return value

    Celery = _DummyCelery  # type: ignore

from app.core.config import settings

broker = settings.CELERY_BROKER_URL or settings.REDIS_URL
backend = settings.CELERY_RESULT_BACKEND or broker

celery_app = Celery(
    "sham_logistics",
    broker=broker,
    backend=backend,
    include=["app.tasks.notification_tasks", "app.tasks.ai_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_retry_delay=30,
    task_routes={
        "app.tasks.notification_tasks.send_email_task": {"queue": "notifications"},
        "app.tasks.ai_tasks.refresh_active_shipments_ai_signals": {"queue": "default"},
    },
    beat_schedule={
        "refresh-active-shipments-ai-signals": {
            "task": "app.tasks.ai_tasks.refresh_active_shipments_ai_signals",
            "schedule": schedule(max(30, settings.AI_SIGNALS_REFRESH_INTERVAL_SECONDS)),
        }
    },
)

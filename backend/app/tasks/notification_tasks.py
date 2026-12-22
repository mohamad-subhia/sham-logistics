from __future__ import annotations

import asyncio

from app.services.email_dispatch import send_email
from app.tasks.celery_app import celery_app


@celery_app.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={"max_retries": 5})
def send_email_task(
    self,
    to: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
) -> bool:
    return asyncio.run(send_email(to, subject, text_body, html_body=html_body))

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sqlalchemy import select, and_

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.shipment import Shipment, ShipmentStatus
from app.services.shipment_service import ShipmentService
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


async def _refresh_active_shipments_risk(batch_size: int) -> dict[str, Any]:
    processed = 0
    updated = 0
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(Shipment.id, Shipment.tenant_id)
                .where(
                    and_(
                        Shipment.deleted_at.is_(None),
                        Shipment.status.in_(
                            [
                                ShipmentStatus.CREATED,
                                ShipmentStatus.ASSIGNED,
                                ShipmentStatus.PICKED_UP,
                                ShipmentStatus.IN_TRANSIT,
                                ShipmentStatus.DELAYED,
                            ]
                        ),
                    )
                )
                .order_by(Shipment.updated_at.desc())
                .limit(max(1, batch_size))
            )
        ).all()
        service = ShipmentService(db)
        for shipment_id, tenant_id in rows:
            processed += 1
            refreshed = await service.recalculate_ai_risk(shipment_id, tenant_id)
            if refreshed is not None:
                updated += 1
    return {"processed": processed, "updated": updated}


@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def refresh_active_shipments_ai_signals(self) -> dict[str, Any]:
    if not settings.AI_SIGNALS_REFRESH_ENABLED:
        return {"status": "disabled", "processed": 0, "updated": 0}
    result = asyncio.run(
        _refresh_active_shipments_risk(settings.AI_SIGNALS_REFRESH_BATCH_SIZE)
    )
    logger.info(
        "AI signals refresh completed processed=%s updated=%s",
        result["processed"],
        result["updated"],
    )
    return {"status": "ok", **result}

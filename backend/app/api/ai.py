from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_tenant_id_from_user
from app.core.database import get_db
from app.models.ai_analysis import AIAnalysis
from app.models.user import User
from app.schemas.ai import (
    AIAnalysisListResponse,
    AIAnalysisResponse,
    AICostSummaryResponse,
    AICostBreakdown,
    AICostTrendResponse,
    AICostTrendPoint,
)

router = APIRouter()


@router.get("/analyses", response_model=AIAnalysisListResponse)
async def list_ai_analyses(
    shipment_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    db: AsyncSession = Depends(get_db),
):
    _ = current_user
    q = select(AIAnalysis).where(AIAnalysis.tenant_id == tenant_id)
    cq = select(func.count(AIAnalysis.id)).where(AIAnalysis.tenant_id == tenant_id)
    if shipment_id:
        q = q.where(AIAnalysis.shipment_id == shipment_id)
        cq = cq.where(AIAnalysis.shipment_id == shipment_id)
    q = q.order_by(AIAnalysis.created_at.desc()).offset(offset).limit(limit)
    rows = (await db.execute(q)).scalars().all()
    total = int((await db.execute(cq)).scalar() or 0)
    return AIAnalysisListResponse(
        items=[
            AIAnalysisResponse(
                id=str(r.id),
                shipment_id=str(r.shipment_id),
                analysis_type=r.analysis_type,
                provider=r.provider,
                model_name=r.model_name,
                risk_score=float(r.risk_score or 0),
                delay_probability=float(r.delay_probability or 0),
                anomaly_score=float(r.anomaly_score or 0),
                confidence_score=float(r.confidence_score or 0),
                explanation=r.explanation,
                factors=r.factors or [],
                analyzed_at=r.analyzed_at.isoformat() if r.analyzed_at else None,
            )
            for r in rows
        ],
        total=total,
    )


@router.get("/cost-summary", response_model=AICostSummaryResponse)
async def ai_cost_summary(
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    db: AsyncSession = Depends(get_db),
):
    _ = current_user
    rows = (
        await db.execute(
            select(
                AIAnalysis.provider,
                func.count(AIAnalysis.id),
                func.coalesce(func.sum(AIAnalysis.cost_usd), 0.0),
            )
            .where(AIAnalysis.tenant_id == tenant_id)
            .group_by(AIAnalysis.provider)
        )
    ).all()
    breakdown = [
        AICostBreakdown(
            provider=str(provider),
            analyses=int(count or 0),
            total_cost_usd=float(total_cost or 0.0),
        )
        for provider, count, total_cost in rows
    ]
    total_cost_usd = round(sum(item.total_cost_usd for item in breakdown), 8)
    total_analyses = sum(item.analyses for item in breakdown)
    return AICostSummaryResponse(
        total_cost_usd=total_cost_usd,
        total_analyses=total_analyses,
        breakdown=breakdown,
    )


@router.get("/cost-trend", response_model=AICostTrendResponse)
async def ai_cost_trend(
    period_days: int = Query(default=30, ge=7, le=365),
    bucket: str = Query(default="day"),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
    db: AsyncSession = Depends(get_db),
):
    _ = current_user
    bucket_norm = bucket.strip().lower()
    if bucket_norm not in {"day", "month"}:
        bucket_norm = "day"
    since = datetime.now(timezone.utc) - timedelta(days=period_days)
    rows = (
        await db.execute(
            select(
                func.date_trunc(bucket_norm, AIAnalysis.created_at).label("bucket_ts"),
                func.count(AIAnalysis.id),
                func.coalesce(func.sum(AIAnalysis.cost_usd), 0.0),
            )
            .where(
                AIAnalysis.tenant_id == tenant_id,
                AIAnalysis.created_at >= since,
            )
            .group_by("bucket_ts")
            .order_by("bucket_ts")
        )
    ).all()
    points = [
        AICostTrendPoint(
            bucket=(
                bucket_ts.date().isoformat()
                if bucket_norm == "day"
                else bucket_ts.strftime("%Y-%m")
            ),
            analyses=int(count or 0),
            total_cost_usd=round(float(total_cost or 0.0), 8),
        )
        for bucket_ts, count, total_cost in rows
    ]
    return AICostTrendResponse(
        period_days=period_days,
        bucket=bucket_norm,
        points=points,
    )

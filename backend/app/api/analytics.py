from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, cast, Date as SA_Date
from uuid import UUID
from datetime import datetime, timezone, timedelta, date

from pydantic import BaseModel

from app.core.database import get_db
from app.api.deps import (
    get_current_user,
    get_tenant_id_from_user,
    require_permission,
    require_platform_operator,
    require_role,
    require_tenant_analytics_actor,
)
from app.models.user import User, UserRole
from app.rbac.permissions import Permission
from app.models.shipment import Shipment, ShipmentStatus
from app.services.analytics_metrics import (
    compute_on_time_delivery_rate_percent,
    compute_overview_metrics,
)
from app.core.cache_service import cache_service

router = APIRouter()

_PERIOD_DAYS = frozenset({"7d", "14d", "30d", "90d"})


class VolumePoint(BaseModel):
    date: str
    shipments: int = 0
    delivered: int = 0
    delayed: int = 0


class VolumeResponse(BaseModel):
    period: str
    points: list[VolumePoint]


@router.post("/cache/warm")
async def warm_analytics_cache(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    # Warm common slices used by dashboard widgets.
    await get_dashboard_metrics(db=db, current_user=current_user)
    for p in ("7d", "14d", "30d"):
        await get_shipment_volume_timeseries(db=db, current_user=current_user, period=p)
    await get_delay_analysis(db=db, current_user=current_user)
    return {"status": "warmed", "tenant_id": str(tenant_id)}


def _period_to_days(period: str) -> int:
    p = (period or "14d").strip().lower()
    if p not in _PERIOD_DAYS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="period must be one of: 7d, 14d, 30d, 90d",
        )
    return int(p.removesuffix("d"))


def _daterange_days(num_days: int) -> tuple[date, date, datetime, datetime]:
    """Inclusive calendar-day window ending today (UTC), with [start_dt, end_dt) timestamp filter."""
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=num_days - 1)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(today + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    return start_date, today, start_dt, end_dt


@router.get("/overview")
async def get_dashboard_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    """
    Get dashboard overview metrics for the current tenant.

    Returns:
    - Total and in-transit shipments
    - On-time delivery rate
    - Average delivery time
    - AI risk metrics
    """
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    cache_key = cache_service.tenant_key(str(tenant_id), "analytics", "overview")
    cached = await cache_service.get(cache_key)
    if cached is not None:
        return cached
    result = await db.execute(
        select(Shipment).where(
            and_(Shipment.tenant_id == tenant_id, Shipment.deleted_at.is_(None))
        )
    )
    shipments = list(result.scalars().all())
    payload = compute_overview_metrics(shipments)
    await cache_service.set(cache_key, payload, ttl_seconds=90)
    return payload


@router.get("/volume", response_model=VolumeResponse)
async def get_shipment_volume_timeseries(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
    period: str = Query("14d", description="Window: 7d, 14d, 30d, or 90d"),
):
    """
    Daily shipment / delivered / delayed counts for charts (tenant-scoped).
    """
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    pnorm = period.strip().lower()
    cache_key = cache_service.tenant_key(str(tenant_id), "analytics", "volume", pnorm)
    cached = await cache_service.get(cache_key)
    if cached is not None:
        return VolumeResponse(**cached)
    days = _period_to_days(pnorm)
    start_date, today, start_dt, end_dt = _daterange_days(days)

    series: dict[str, dict[str, int]] = {}
    d = start_date
    while d <= today:
        series[d.isoformat()] = {"shipments": 0, "delivered": 0, "delayed": 0}
        d += timedelta(days=1)

    base_filter = and_(
        Shipment.tenant_id == tenant_id,
        Shipment.deleted_at.is_(None),
    )

    created_day = cast(Shipment.created_at, SA_Date)
    q_created = (
        select(created_day, func.count())
        .where(
            base_filter,
            Shipment.created_at >= start_dt,
            Shipment.created_at < end_dt,
        )
        .group_by(created_day)
    )
    res_c = await db.execute(q_created)
    for day_val, cnt in res_c.all():
        key = day_val.isoformat() if hasattr(day_val, "isoformat") else str(day_val)
        if key in series:
            series[key]["shipments"] = int(cnt)

    delivered_ts = func.coalesce(
        Shipment.delivered_at,
        Shipment.actual_delivery,
        Shipment.updated_at,
        Shipment.created_at,
    )
    delivered_day = cast(delivered_ts, SA_Date)
    q_del = (
        select(delivered_day, func.count())
        .where(
            base_filter,
            Shipment.status == ShipmentStatus.DELIVERED,
            delivered_ts >= start_dt,
            delivered_ts < end_dt,
        )
        .group_by(delivered_day)
    )
    res_d = await db.execute(q_del)
    for day_val, cnt in res_d.all():
        key = day_val.isoformat() if hasattr(day_val, "isoformat") else str(day_val)
        if key in series:
            series[key]["delivered"] = int(cnt)

    delayed_ts = func.coalesce(Shipment.updated_at, Shipment.created_at)
    delayed_day = cast(delayed_ts, SA_Date)
    q_delayed = (
        select(delayed_day, func.count())
        .where(
            base_filter,
            Shipment.status == ShipmentStatus.DELAYED,
            delayed_ts >= start_dt,
            delayed_ts < end_dt,
        )
        .group_by(delayed_day)
    )
    res_z = await db.execute(q_delayed)
    for day_val, cnt in res_z.all():
        key = day_val.isoformat() if hasattr(day_val, "isoformat") else str(day_val)
        if key in series:
            series[key]["delayed"] = int(cnt)

    points = [
        VolumePoint(
            date=k,
            shipments=v["shipments"],
            delivered=v["delivered"],
            delayed=v["delayed"],
        )
        for k, v in sorted(series.items(), key=lambda kv: kv[0])
    ]
    payload = VolumeResponse(period=pnorm, points=points)
    await cache_service.set(cache_key, payload.model_dump(), ttl_seconds=120)
    return payload


@router.get("/shipments/volume")
async def get_shipment_volume(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
    days: int = Query(30, ge=1, le=365),
):
    """
    Get shipment volume over time (past N days).

    Returns daily shipment counts.
    """
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    cache_key = cache_service.tenant_key(
        str(tenant_id), "analytics", "shipment-volume", str(days)
    )
    cached = await cache_service.get(cache_key)
    if cached is not None:
        return cached
    result = await db.execute(
        select(Shipment)
        .where(
            and_(
                Shipment.tenant_id == tenant_id,
                Shipment.deleted_at.is_(None),
                Shipment.created_at
                >= datetime.now(timezone.utc) - timedelta(days=days),
            )
        )
        .order_by(Shipment.created_at)
    )
    shipments = result.scalars().all()

    volume_by_day = {}
    for shipment in shipments:
        day = shipment.created_at.date().isoformat()
        volume_by_day[day] = volume_by_day.get(day, 0) + 1

    payload = {
        "period_days": days,
        "total_shipments": len(shipments),
        "volume_by_day": volume_by_day,
    }
    await cache_service.set(cache_key, payload, ttl_seconds=120)
    return payload


@router.get("/delays")
async def get_delay_analysis(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    """
    Analyze delays across shipments.

    Returns:
    - Count and percentage of delayed shipments
    - Most common delay factors
    - Risk score distribution
    """
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    cache_key = cache_service.tenant_key(str(tenant_id), "analytics", "delays")
    cached = await cache_service.get(cache_key)
    if cached is not None:
        return cached
    result = await db.execute(
        select(Shipment).where(
            and_(Shipment.tenant_id == tenant_id, Shipment.deleted_at.is_(None))
        )
    )
    shipments = result.scalars().all()

    if not shipments:
        payload = {
            "total_delayed": 0,
            "delay_percentage": 0,
            "average_risk_score": 0,
            "high_risk_shipments": 0,
            "delay_factors": {},
        }
        await cache_service.set(cache_key, payload, ttl_seconds=120)
        return payload

    delayed = [s for s in shipments if s.status == ShipmentStatus.DELAYED]
    delay_count = len(delayed)
    delay_pct = (delay_count / len(shipments) * 100) if shipments else 0

    all_factors = {}
    for shipment in shipments:
        if shipment.ai_risk_factors:
            for factor in shipment.ai_risk_factors:
                name = factor.get("name", "unknown")
                all_factors[name] = all_factors.get(name, 0) + 1

    high_risk = sum(1 for s in shipments if s.ai_risk_score > 0.7)

    payload = {
        "total_delayed": delay_count,
        "delay_percentage": round(delay_pct, 2),
        "average_risk_score": round(
            sum(s.ai_risk_score for s in shipments) / len(shipments), 4
        ),
        "high_risk_shipments": high_risk,
        "top_delay_factors": dict(
            sorted(all_factors.items(), key=lambda x: x[1], reverse=True)[:5]
        ),
    }
    await cache_service.set(cache_key, payload, ttl_seconds=120)
    return payload


@router.get("/revenue")
async def get_revenue_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    """
    Platform-wide revenue analytics (aggregated — platform operators only).
    """
    result = await db.execute(select(Shipment))
    all_shipments = result.scalars().all()

    total_revenue = sum(s.total_price for s in all_shipments)
    avg_value = (
        total_revenue / len(all_shipments) if all_shipments else 0
    )

    by_status = {}
    for shipment in all_shipments:
        status = shipment.status.value
        by_status[status] = by_status.get(status, 0) + shipment.total_price

    return {
        "scope": "platform",
        "total_revenue": round(total_revenue, 2),
        "total_shipments": len(all_shipments),
        "average_shipment_value": round(avg_value, 2),
        "revenue_by_status": {k: round(v, 2) for k, v in by_status.items()},
    }


@router.get("/tenant/revenue")
async def get_tenant_revenue_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    """Tenant-scoped revenue summary (organization reports only)."""
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    result = await db.execute(
        select(Shipment).where(
            and_(Shipment.tenant_id == tenant_id, Shipment.deleted_at.is_(None))
        )
    )
    shipments = list(result.scalars().all())
    total_revenue = sum(s.total_price for s in shipments)
    avg_value = total_revenue / len(shipments) if shipments else 0

    by_status: dict[str, float] = {}
    for shipment in shipments:
        status_key = shipment.status.value
        by_status[status_key] = by_status.get(status_key, 0) + shipment.total_price

    return {
        "scope": "tenant",
        "tenant_id": str(tenant_id),
        "total_revenue": round(total_revenue, 2),
        "total_shipments": len(shipments),
        "average_shipment_value": round(avg_value, 2),
        "revenue_by_status": {k: round(v, 2) for k, v in by_status.items()},
    }


@router.get("/reports/summary")
async def get_tenant_reports_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    """Consolidated tenant report KPIs — strictly scoped to the caller's organization."""
    tenant_id = current_user.tenant_id
    assert tenant_id is not None
    result = await db.execute(
        select(Shipment).where(
            and_(Shipment.tenant_id == tenant_id, Shipment.deleted_at.is_(None))
        )
    )
    shipments = list(result.scalars().all())
    overview = compute_overview_metrics(shipments)
    user_count = await db.scalar(
        select(func.count())
        .select_from(User)
        .where(User.tenant_id == tenant_id, User.deleted_at.is_(None))
    ) or 0
    return {
        "scope": "tenant",
        "tenant_id": str(tenant_id),
        "users_total": int(user_count),
        **overview,
    }


@router.get("/performance")
async def get_performance_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(
        require_role(UserRole.ADMIN, UserRole.LOGISTICS_MANAGER)
    ),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """
    Get driver/route performance metrics.

    Returns performance statistics by driver.
    """
    result = await db.execute(
        select(Shipment).where(Shipment.tenant_id == tenant_id)
    )
    shipments = result.scalars().all()

    by_driver = {}
    for shipment in shipments:
        if shipment.driver_id:
            driver_id = str(shipment.driver_id)
            if driver_id not in by_driver:
                by_driver[driver_id] = {
                    "total": 0,
                    "delivered": 0,
                    "delayed": 0,
                    "on_time_rate": 0,
                }

            by_driver[driver_id]["total"] += 1

            if shipment.status == ShipmentStatus.DELIVERED:
                by_driver[driver_id]["delivered"] += 1

            if shipment.status == ShipmentStatus.DELAYED:
                by_driver[driver_id]["delayed"] += 1

    for driver_id, stats in by_driver.items():
        driver_rows = [s for s in shipments if s.driver_id and str(s.driver_id) == driver_id]
        stats["on_time_rate"] = compute_on_time_delivery_rate_percent(driver_rows)

    return {
        "total_drivers": len(by_driver),
        "performance_by_driver": by_driver,
    }


@router.get("/ai-operations/overview")
async def org_ai_operations_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    from app.services.org_ai_operations_service import OrgAiOperationsService

    return await OrgAiOperationsService(db, current_user.tenant_id).get_overview()


@router.get("/ai-operations/map")
async def org_ai_operations_map(
    limit: int = Query(default=250, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    from app.services.org_ai_operations_service import OrgAiOperationsService

    return await OrgAiOperationsService(db, current_user.tenant_id).get_map(limit=limit)


@router.get("/ai-operations/shipments/{shipment_id}")
async def org_ai_operations_shipment(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tenant_analytics_actor),
):
    from app.services.org_ai_operations_service import OrgAiOperationsService

    detail = await OrgAiOperationsService(db, current_user.tenant_id).get_shipment(
        shipment_id
    )
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shipment not found",
        )
    return detail

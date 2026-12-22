"""Platform admin tenant and user management (Phase 12 RBAC)."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone, timedelta
from typing import Any, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission, require_role
from app.audit.events import AuditEvent
from app.core.database import AsyncSessionLocal, get_db
from app.core.redis import RedisManager
from app.core.config import settings
from app.core.security import get_password_hash
from app.models.billing import BillingPlanModel, Subscription, SubscriptionStatus
from app.models.ai_analysis import AIAnalysis
from app.models.shipment import Shipment
from app.models.tenant import BillingPlan, Tenant
from app.models.user import User, UserRole
from app.rbac.hierarchy import PLATFORM_OPERATOR_ROLES
from app.rbac.permissions import Permission
from app.schemas.user import UserResponse
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import audit_context_from_request
from app.services.user_management_service import UserManagementService, validate_password_strength
from app.core.security import verify_token
from app.ai.services.cost_policy import tenant_cost_policy

_TENANT_UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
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


def _tenant_id_from_redis_key(key: str) -> str | None:
    lowered = key.lower()
    if ":global:" in lowered or lowered.startswith("budget:global:"):
        return None
    match = _TENANT_UUID_RE.search(key)
    if not match:
        return None
    return _normalize_tenant_id(match.group(0))


async def _all_tenant_names(db: AsyncSession) -> dict[str, str]:
    rows = (await db.execute(select(Tenant.id, Tenant.name))).all()
    return {str(tenant_id): str(tenant_name) for tenant_id, tenant_name in rows}


async def _collect_tenant_ids_from_redis(redis, today: str) -> set[str]:
    tenant_ids: set[str] = set()
    patterns = (
        f"quota:*:route:day:{today}",
        f"budget:*:external:usd:{today}",
        f"cost:trace:*:{today}",
    )
    for pattern in patterns:
        for key in await redis.keys(pattern):
            tid = _tenant_id_from_redis_key(key)
            if tid:
                tenant_ids.add(tid)
    return tenant_ids

router = APIRouter()


class PlatformOrgAdminCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8)


class PlatformPasswordResetRequest(BaseModel):
    new_password: str = Field(..., min_length=8)


class TenantStatusRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=500)


class TenantPlanUpdateRequest(BaseModel):
    plan: str = Field(..., description="free, pro, or enterprise")


def _apply_plan_to_tenant(tenant: Tenant, plan_key: str) -> None:
    from app.services.billing_service import billing_service

    billing_service.apply_plan_to_tenant(tenant, plan_key)


@router.get("/analytics")
async def platform_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    """Platform-wide analytics for super admins."""
    tenants_total = await db.scalar(select(func.count()).select_from(Tenant)) or 0
    tenants_active = await db.scalar(
        select(func.count()).select_from(Tenant).where(Tenant.is_active == True)  # noqa: E712
    ) or 0
    users_total = await db.scalar(select(func.count()).select_from(User)) or 0
    users_active = await db.scalar(
        select(func.count()).select_from(User).where(User.is_active == True)  # noqa: E712
    ) or 0
    shipments_total = await db.scalar(select(func.count()).select_from(Shipment)) or 0

    role_rows = await db.execute(
        select(User.role, func.count())
        .where(User.tenant_id.isnot(None))
        .group_by(User.role)
    )
    users_by_role = {str(r[0].value): r[1] for r in role_rows.all()}

    return {
        "tenants_total": tenants_total,
        "tenants_active": tenants_active,
        "users_total": users_total,
        "users_active": users_active,
        "shipments_total": shipments_total,
        "users_by_role": users_by_role,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/analytics/ai-costs")
async def platform_ai_cost_analytics(
    tenant_id: UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    """Platform-wide AI usage/cost breakdown by tenant and provider."""
    tenant_filter = AIAnalysis.tenant_id == tenant_id if tenant_id else True
    tenant_rows = (
        await db.execute(
            select(
                Tenant.id,
                Tenant.name,
                func.count(AIAnalysis.id),
                func.coalesce(func.sum(AIAnalysis.cost_usd), 0.0),
            )
            .select_from(Tenant)
            .join(AIAnalysis, AIAnalysis.tenant_id == Tenant.id, isouter=True)
            .where(Tenant.id == tenant_id if tenant_id else True)
            .group_by(Tenant.id, Tenant.name)
            .order_by(func.coalesce(func.sum(AIAnalysis.cost_usd), 0.0).desc())
        )
    ).all()
    provider_rows = (
        await db.execute(
            select(
                AIAnalysis.provider,
                func.count(AIAnalysis.id),
                func.coalesce(func.sum(AIAnalysis.cost_usd), 0.0),
            )
            .where(tenant_filter)
            .group_by(AIAnalysis.provider)
            .order_by(func.coalesce(func.sum(AIAnalysis.cost_usd), 0.0).desc())
        )
    ).all()

    top_tenants = [
        {
            "tenant_id": str(tenant_id),
            "tenant_name": str(tenant_name),
            "analyses": int(analyses or 0),
            "total_cost_usd": round(float(total_cost or 0.0), 8),
        }
        for tenant_id, tenant_name, analyses, total_cost in tenant_rows
    ]
    by_provider = [
        {
            "provider": str(provider),
            "analyses": int(analyses or 0),
            "total_cost_usd": round(float(total_cost or 0.0), 8),
        }
        for provider, analyses, total_cost in provider_rows
    ]
    total_cost_usd = round(sum(item["total_cost_usd"] for item in top_tenants), 8)
    total_analyses = sum(item["analyses"] for item in top_tenants)
    active_tenants_with_ai = sum(1 for item in top_tenants if item["analyses"] > 0)
    return {
        "total_cost_usd": total_cost_usd,
        "total_analyses": total_analyses,
        "active_tenants_with_ai": active_tenants_with_ai,
        "top_tenants": top_tenants[:20],
        "by_provider": by_provider,
    }


@router.get("/analytics/ai-costs/trend")
async def platform_ai_cost_trend(
    tenant_id: UUID | None = Query(default=None),
    period_days: int = Query(default=30, ge=7, le=365),
    bucket: str = Query(default="day"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    bucket_norm = bucket.strip().lower()
    if bucket_norm not in {"day", "month"}:
        bucket_norm = "day"
    since = datetime.now(timezone.utc) - timedelta(days=period_days)
    filters = [AIAnalysis.created_at >= since]
    if tenant_id:
        filters.append(AIAnalysis.tenant_id == tenant_id)
    rows = (
        await db.execute(
            select(
                func.date_trunc(bucket_norm, AIAnalysis.created_at).label("bucket_ts"),
                func.count(AIAnalysis.id),
                func.coalesce(func.sum(AIAnalysis.cost_usd), 0.0),
            )
            .where(*filters)
            .group_by("bucket_ts")
            .order_by("bucket_ts")
        )
    ).all()
    points = [
        {
            "bucket": (
                bucket_ts.date().isoformat()
                if bucket_norm == "day"
                else bucket_ts.strftime("%Y-%m")
            ),
            "analyses": int(count or 0),
            "total_cost_usd": round(float(total_cost or 0.0), 8),
        }
        for bucket_ts, count, total_cost in rows
    ]
    return {
        "tenant_id": str(tenant_id) if tenant_id else None,
        "period_days": period_days,
        "bucket": bucket_norm,
        "points": points,
    }


@router.get("/analytics/ai-usage-live")
async def platform_ai_usage_live(
    tenant_id: UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    redis = await RedisManager.get_instance()
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y%m%d")
    minute = now.strftime("%Y%m%d%H%M")
    tenant_name_map = await _all_tenant_names(db)
    if tenant_id:
        norm = _normalize_tenant_id(str(tenant_id))
        tenant_ids = [norm] if norm and norm in tenant_name_map else []
    else:
        redis_ids = await _collect_tenant_ids_from_redis(redis, today)
        tenant_ids = sorted(tid for tid in redis_ids if tid in tenant_name_map)
    items = []
    for tid in tenant_ids:
        route_minute = int(await redis.get(f"quota:{tid}:route:minute:{minute}") or 0)
        route_day = int(await redis.get(f"quota:{tid}:route:day:{today}") or 0)
        geocode_day = int(await redis.get(f"quota:{tid}:geocode:day:{today}") or 0)
        budget_day = float(await redis.get(f"budget:{tid}:external:usd:{today}") or 0.0)
        items.append(
            {
                "tenant_id": tid,
                "tenant_name": tenant_name_map[tid],
                "route_requests_minute": route_minute,
                "route_requests_day": route_day,
                "geocode_requests_day": geocode_day,
                "budget_spent_usd": round(budget_day, 6),
                "budget_limit_usd": settings.TENANT_DAILY_AI_BUDGET_USD,
                "ai_calls_enabled": budget_day <= settings.TENANT_DAILY_AI_BUDGET_USD,
                "limits": {
                    "route_per_minute": settings.TENANT_ROUTE_REQUESTS_PER_MINUTE_LIMIT,
                    "route_per_day": settings.TENANT_ROUTE_REQUESTS_PER_DAY_LIMIT,
                    "geocode_per_day": settings.TENANT_GEOCODING_REQUESTS_PER_DAY_LIMIT,
                },
            }
        )
    return {"items": items, "generated_at": now.isoformat()}


@router.post("/analytics/ai-usage-live/reset")
async def platform_ai_usage_live_reset(
    tenant_id: UUID = Query(...),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    if settings.ENVIRONMENT.lower() in {"production", "prod"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Quota reset is disabled in production",
        )
    redis = await RedisManager.get_instance()
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y%m%d")
    minute = now.strftime("%Y%m%d%H%M")
    tid = str(tenant_id)
    keys = [
        f"quota:{tid}:route:minute:{minute}",
        f"quota:{tid}:route:day:{today}",
        f"quota:{tid}:geocode:day:{today}",
        f"budget:{tid}:external:usd:{today}",
    ]
    deleted = int(await redis.delete(*keys))
    return {"tenant_id": tid, "deleted_keys": deleted, "status": "reset"}


@router.get("/analytics/external-costs/daily")
async def platform_external_costs_daily(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    """Daily external API spend and per-tenant aggregation (test cost guard visibility)."""
    _ = current_user
    redis = await RedisManager.get_instance()
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y%m%d")
    payload = await _build_external_costs_payload(redis=redis, now=now, today=today, db=db)
    return payload


def _guard_state_from_ratio(ratio: float) -> str:
    if ratio >= float(settings.GLOBAL_EXTERNAL_COST_BLOCK_RATIO):
        return "blocked"
    if ratio >= float(settings.GLOBAL_EXTERNAL_COST_WARN_RATIO):
        return "warning"
    return "safe"


def _parse_trace_line(row: str) -> tuple[datetime, str, str, float] | None:
    try:
        ts_s, tenant_id, api_type, cost_s = row.split("|", 3)
        ts = datetime.fromisoformat(ts_s.replace("Z", "+00:00"))
        return ts, tenant_id, api_type, float(cost_s)
    except Exception:
        return None


async def _resolve_tenant_names(db: AsyncSession, tenant_ids: list[str]) -> dict[str, str]:
    name_map = await _all_tenant_names(db)
    resolved: dict[str, str] = {}
    for raw in tenant_ids:
        norm = _normalize_tenant_id(raw)
        if norm and norm in name_map:
            resolved[norm] = name_map[norm]
            if raw and raw != norm:
                resolved[raw] = name_map[norm]
    return resolved


async def _build_external_costs_payload(*, redis, now: datetime, today: str, db: AsyncSession | None = None) -> dict[str, Any]:
    tenant_keys = await redis.keys(f"budget:*:external:usd:{today}")
    tenant_name_map = await _all_tenant_names(db) if db is not None else {}
    budget_key_by_tid: dict[str, str] = {}
    for key in tenant_keys:
        tid = _tenant_id_from_redis_key(key)
        if not tid or tid not in tenant_name_map:
            continue
        budget_key_by_tid.setdefault(tid, key)

    items: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []
    predictive_signals: list[dict[str, Any]] = []
    minute_points: dict[str, float] = {}
    hour_points: dict[str, float] = {}

    for tid, key in sorted(budget_key_by_tid.items()):
        tenant_name = tenant_name_map[tid]
        amount = float(await redis.get(key) or 0.0)
        projected = float(await tenant_cost_policy.projected_end_of_day_cost(tid))
        risk_score = float(await tenant_cost_policy.tenant_risk_score(tid))
        strategy = await tenant_cost_policy.evaluate_cost_strategy(tid)
        items.append({"tenant_id": tid, "tenant_name": tenant_name, "total_cost": round(amount, 6)})
        predictive_signals.append(
            {
                "tenant_id": tid,
                "tenant_name": tenant_name,
                "spent_today": round(amount, 6),
                "risk_score": round(risk_score, 4),
                "projected_end_of_day_cost": round(projected, 6),
                "projected_ratio": round(
                    projected / max(float(settings.TENANT_DAILY_AI_BUDGET_USD), 0.000001), 4
                ),
                "decision_level": strategy.get("level"),
                "decision_action": strategy.get("action"),
                "decision_reason": strategy.get("reason"),
            }
        )
        if amount >= settings.TENANT_DAILY_AI_BUDGET_USD * 0.8:
            anomalies.append(
                {
                    "tenant_id": tid,
                    "tenant_name": tenant_name,
                    "type": "tenant_threshold_exceeded",
                    "severity": "warning",
                    "value": round(amount, 6),
                }
            )
        if projected >= settings.TENANT_DAILY_AI_BUDGET_USD:
            anomalies.append(
                {
                    "tenant_id": tid,
                    "tenant_name": tenant_name,
                    "type": "predictive_threshold_breach",
                    "severity": "warning",
                    "value": round(projected, 6),
                }
            )

        geocode_count = int(await redis.get(f"cost:calls:{tid}:{today}:geocoding") or 0)
        if geocode_count >= 250:
            anomalies.append(
                {
                    "tenant_id": tid,
                    "tenant_name": tenant_name,
                    "type": "abnormal_geocoding_frequency",
                    "severity": "warning",
                    "value": geocode_count,
                }
            )

        trace_key = f"cost:trace:{tid}:{today}"
        trace_rows = await redis.lrange(trace_key, 0, 200)
        parsed = [p for p in (_parse_trace_line(r) for r in trace_rows) if p is not None]
        parsed.sort(key=lambda row: row[0])
        for ts, _tenant, _api, cost in parsed:
            minute_bucket = ts.strftime("%H:%M")
            hour_bucket = ts.strftime("%Y-%m-%d %H:00")
            minute_points[minute_bucket] = minute_points.get(minute_bucket, 0.0) + float(cost)
            hour_points[hour_bucket] = hour_points.get(hour_bucket, 0.0) + float(cost)

        # Sudden spike / repeated bursts in a short window.
        if len(parsed) >= 8:
            recent = [row for row in parsed if (now - row[0]).total_seconds() <= 120]
            if len(recent) >= 8:
                anomalies.append(
                    {
                        "tenant_id": tid,
                        "tenant_name": tenant_name,
                        "type": "sudden_api_spike",
                        "severity": "critical",
                        "value": len(recent),
                    }
                )
            if len(recent) >= 6 and len({row[2] for row in recent}) == 1:
                anomalies.append(
                    {
                        "tenant_id": tid,
                        "tenant_name": tenant_name,
                        "type": "repeated_identical_requests",
                        "severity": "warning",
                        "value": len(recent),
                    }
                )

    items.sort(key=lambda row: row["total_cost"], reverse=True)
    global_total = float(await redis.get(f"budget:global:external:eur:{today}") or 0.0)
    budget = float(settings.GLOBAL_EXTERNAL_DAILY_BUDGET_EUR)
    ratio = global_total / max(budget, 0.000001)
    state = _guard_state_from_ratio(ratio)

    last_60m = sorted(minute_points.items())[-60:]
    last_24h = sorted(hour_points.items())[-24:]

    return {
        "generated_at": now.isoformat(),
        "global_total_cost": round(global_total, 6),
        "global_budget": budget,
        "global_budget_ratio": round(ratio, 4),
        "guard_state": state,
        "warn_mode": state == "warning",
        "blocked": state == "blocked",
        "anomalies": anomalies,
        "predictive_signals": sorted(
            predictive_signals, key=lambda s: float(s.get("risk_score", 0.0)), reverse=True
        ),
        "trend_60m": [{"bucket": k, "cost": round(v, 6)} for k, v in last_60m],
        "trend_24h": [{"bucket": k, "cost": round(v, 6)} for k, v in last_24h],
        "items": items,
    }


@router.get("/analytics/external-costs/stream")
async def platform_external_costs_stream(
    request: Request,
    token: str = Query(default=""),
):
    """SSE stream for event-driven cost-guard updates (platform operators only)."""
    payload = verify_token(token, token_type="access")
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    async with AsyncSessionLocal() as db:
        user = await db.get(User, UUID(str(payload["sub"])))
        if not user or user.role not in {UserRole.PLATFORM_ADMIN, UserRole.SUPER_ADMIN}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    async def event_gen():
        redis = await RedisManager.get_instance()
        previous: dict[str, Any] | None = None
        keepalive_counter = 0
        async with AsyncSessionLocal() as stream_db:
            while True:
                if await request.is_disconnected():
                    break
                now = datetime.now(timezone.utc)
                today = now.strftime("%Y%m%d")
                snap = await _build_external_costs_payload(redis=redis, now=now, today=today, db=stream_db)
                emit = previous is None
                if previous is not None:
                    delta_cost = abs(float(snap["global_total_cost"]) - float(previous["global_total_cost"]))
                    delta_ratio = abs(float(snap["global_budget_ratio"]) - float(previous["global_budget_ratio"]))
                    guard_state_changed = snap.get("guard_state") != previous.get("guard_state")
                    anomaly_changed = len(snap.get("anomalies", [])) != len(previous.get("anomalies", []))
                    top_tenant_changed = (snap.get("items") or [{}])[0:1] != (previous.get("items") or [{}])[0:1]
                    predictive_changed = (snap.get("predictive_signals") or [{}])[0:1] != (
                        previous.get("predictive_signals") or [{}]
                    )[0:1]
                    emit = (
                        delta_cost >= 0.01
                        or delta_ratio >= 0.01
                        or guard_state_changed
                        or anomaly_changed
                        or top_tenant_changed
                        or predictive_changed
                    )
                if emit:
                    yield f"event: cost_guard_update\ndata: {json.dumps(snap, ensure_ascii=False)}\n\n"
                    previous = snap
                    keepalive_counter = 0
                else:
                    keepalive_counter += 1
                    if keepalive_counter >= 5:
                        yield "event: keepalive\ndata: {}\n\n"
                        keepalive_counter = 0
                await asyncio.sleep(3.0)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/tenants/{tenant_id}/org-admin",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_org_admin_for_tenant(
    tenant_id: UUID,
    body: PlatformOrgAdminCreateRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_CREATE_ORG_ADMIN)),
):
    """Create an org_admin account for a tenant (super_admin only)."""
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    try:
        validate_password_strength(body.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    em = body.email.strip().lower()
    dupe = await db.scalar(
        select(User.id)
        .where(User.tenant_id == tenant_id, func.lower(User.email) == em)
        .limit(1)
    )
    if dupe:
        raise HTTPException(status_code=409, detail="Email already exists for this tenant")

    user = User(
        id=uuid4(),
        email=body.email.strip(),
        hashed_password=get_password_hash(body.password),
        full_name=body.full_name.strip(),
        role=UserRole.ORG_ADMIN,
        tenant_id=tenant_id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await db.flush()

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_user_event(
        AuditEvent.USER_CREATED,
        user_id=user.id,
        tenant_id=tenant_id,
        new_values={"email": user.email, "role": user.role.value, "created_by_platform": True},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.get("/tenants-overview")
async def list_tenants_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
):
    """Tenants with user counts and subscription summary for platform control center."""
    tenants = (await db.scalars(select(Tenant).order_by(Tenant.created_at.desc()))).all()
    items = []
    for tenant in tenants:
        user_count = await db.scalar(
            select(func.count())
            .select_from(User)
            .where(
                User.tenant_id == tenant.id,
                User.deleted_at.is_(None),
                User.role.not_in(tuple(PLATFORM_OPERATOR_ROLES)),
            )
        ) or 0
        sub = await db.scalar(
            select(Subscription).where(Subscription.tenant_id == tenant.id).limit(1)
        )
        items.append(
            {
                "id": str(tenant.id),
                "name": tenant.name,
                "slug": tenant.slug,
                "plan": tenant.plan.value,
                "is_active": tenant.is_active,
                "max_shipments": tenant.max_shipments,
                "max_users": tenant.max_users,
                "ai_enabled": tenant.ai_enabled,
                "real_time_tracking": tenant.real_time_tracking,
                "features": tenant.features or {},
                "created_at": tenant.created_at.isoformat(),
                "user_count": int(user_count),
                "subscription": {
                    "status": sub.status.value if sub else None,
                    "shipments_used": sub.shipments_used if sub else 0,
                    "ai_requests_used": sub.ai_requests_used if sub else 0,
                    "monthly_price": sub.monthly_price if sub else 0,
                }
                if sub
                else None,
            }
        )
    return {"total": len(items), "tenants": items}


@router.patch("/tenants/{tenant_id}/plan")
async def update_tenant_plan(
    tenant_id: UUID,
    body: TenantPlanUpdateRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
):
    """Assign a billing plan to a tenant (platform operator)."""
    from app.services.billing_service import billing_service

    plan_key = body.plan.strip().lower()
    if plan_key not in billing_service.PLAN_LIMITS:
        raise HTTPException(status_code=400, detail="Invalid plan. Use free, pro, or enterprise.")

    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    plan_row = await db.scalar(
        select(BillingPlanModel).where(BillingPlanModel.plan_type == BillingPlan(plan_key))
    )
    if not plan_row:
        raise HTTPException(status_code=404, detail="Billing plan not found in catalog")

    old_plan = tenant.plan.value
    _apply_plan_to_tenant(tenant, plan_key)

    sub = await db.scalar(select(Subscription).where(Subscription.tenant_id == tenant_id).limit(1))
    if sub:
        sub.plan_id = plan_row.id
        sub.monthly_price = billing_service.PLAN_PRICES[plan_key]["monthly"] / 100
        if sub.status == SubscriptionStatus.TRIALING:
            sub.status = SubscriptionStatus.ACTIVE

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_security_event(
        AuditEvent.TENANT_PLAN_CHANGED,
        tenant_id=tenant_id,
        old_values={"plan": old_plan},
        new_values={"plan": plan_key, "tenant_id": str(tenant_id)},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(tenant)
    return {
        "id": str(tenant.id),
        "plan": tenant.plan.value,
        "max_shipments": tenant.max_shipments,
        "max_users": tenant.max_users,
    }


@router.patch("/tenants/{tenant_id}/suspend")
async def suspend_tenant(
    tenant_id: UUID,
    body: TenantStatusRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
):
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    features: dict[str, Any] = dict(tenant.features or {})
    features["suspended"] = True
    tenant.features = features
    tenant.is_active = False
    await db.flush()

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_security_event(
        AuditEvent.TENANT_SUSPENDED,
        tenant_id=tenant_id,
        new_values={"reason": body.reason, "tenant_id": str(tenant_id)},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return {"id": str(tenant.id), "is_active": False, "suspended": True}


@router.patch("/tenants/{tenant_id}/activate")
async def activate_tenant(
    tenant_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
):
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    features: dict[str, Any] = dict(tenant.features or {})
    features.pop("suspended", None)
    tenant.features = features
    tenant.is_active = True
    await db.flush()

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_security_event(
        AuditEvent.TENANT_ACTIVATED,
        tenant_id=tenant_id,
        new_values={"tenant_id": str(tenant_id)},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return {"id": str(tenant.id), "is_active": True, "suspended": False}


@router.patch("/tenants/{tenant_id}/deactivate")
async def deactivate_tenant(
    tenant_id: UUID,
    body: TenantStatusRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_MANAGE_TENANTS)),
):
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    tenant.is_active = False
    await db.flush()

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_security_event(
        AuditEvent.TENANT_DEACTIVATED,
        tenant_id=tenant_id,
        new_values={"reason": body.reason, "tenant_id": str(tenant_id)},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return {"id": str(tenant.id), "is_active": False}


@router.post("/tenants/{tenant_id}/reset-usage")
async def reset_tenant_usage(
    tenant_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_RESET_USAGE)),
):
    """Reset subscription usage counters for a tenant."""
    subs = (
        await db.scalars(
            select(Subscription).where(Subscription.tenant_id == tenant_id)
        )
    ).all()
    if not subs:
        raise HTTPException(status_code=404, detail="No subscription found for tenant")

    for sub in subs:
        sub.shipments_used = 0
        sub.ai_requests_used = 0
        sub.user_usage = 0
        sub.shipment_usage = 0

    audit_ctx = audit_context_from_request(current_user, http_request)
    await AuditLoggerService(db).log_security_event(
        AuditEvent.TENANT_USAGE_RESET,
        tenant_id=tenant_id,
        new_values={"tenant_id": str(tenant_id), "subscriptions_reset": len(subs)},
        audit_ctx=audit_ctx,
    )
    await db.commit()
    return {"tenant_id": str(tenant_id), "subscriptions_reset": len(subs)}


@router.post("/tenants/{tenant_id}/users/{user_id}/reset-password", response_model=UserResponse)
async def platform_reset_user_password(
    tenant_id: UUID,
    user_id: UUID,
    body: PlatformPasswordResetRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_RESET_PASSWORD)),
):
    svc = UserManagementService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    user = await svc.reset_user_password(
        tenant_id=tenant_id,
        user_id=user_id,
        new_password=body.new_password,
        actor=current_user,
        audit_ctx=audit_ctx,
    )
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.get("/alerts")
async def platform_alerts(
    limit: int = Query(default=20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    from app.services.platform_alerts_service import PlatformAlertsService

    _ = current_user
    return await PlatformAlertsService(db).get_alerts(limit=limit)


@router.get("/ai-command-center/overview")
async def ai_command_center_overview(
    tenant_id: UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    from app.services.ai_command_center_service import AiCommandCenterService

    _ = current_user
    return await AiCommandCenterService(db).get_overview(tenant_id)


@router.get("/ai-command-center/map")
async def ai_command_center_map(
    tenant_id: UUID | None = Query(default=None),
    limit: int = Query(default=250, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    from app.services.ai_command_center_service import AiCommandCenterService

    _ = current_user
    return await AiCommandCenterService(db).get_map(tenant_id, limit=limit)


@router.get("/ai-command-center/shipments/{shipment_id}")
async def ai_command_center_shipment(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission(Permission.PLATFORM_ANALYTICS)),
):
    from app.services.ai_command_center_service import AiCommandCenterService

    _ = current_user
    detail = await AiCommandCenterService(db).get_shipment_intelligence(shipment_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    return detail

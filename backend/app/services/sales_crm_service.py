"""Sales CRM workflows (Phase 15)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.events import AuditEvent, AuditEntityType
from app.models.billing import BillingPlanModel, Subscription, SubscriptionStatus
from app.models.sales_crm import (
    SalesActivity,
    SalesActivityType,
    SalesContactInquiry,
    SalesInAppNotification,
    SalesInquiryStatus,
    SalesInquiryType,
    SalesLead,
    SalesLeadNote,
    SalesLeadSource,
    SalesLeadStatus,
)
from app.models.tenant import BillingPlan, Tenant
from app.models.user import User, UserRole
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import AuditContext
from app.services.email_dispatch import send_email
from app.websocket.events import create_sales_crm_event
from app.websocket.manager import manager as ws_manager

logger = logging.getLogger(__name__)

_PLATFORM_ROLES = frozenset({UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN})
_SALES_ROLES = frozenset({UserRole.SALES_MANAGER, UserRole.SALES_AGENT})
_OPEN_LEAD_STATUSES = (
    SalesLeadStatus.NEW,
    SalesLeadStatus.CONTACTED,
    SalesLeadStatus.QUALIFIED,
)
CRM_OWNER_SLUG = "sham"


class SalesCrmService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._audit = AuditLoggerService(db)

    def _can_view_all(self, user: User) -> bool:
        return user.role in _PLATFORM_ROLES

    async def _resolve_owner_tenant_id(self) -> Optional[UUID]:
        row = await self._db.scalar(
            select(Tenant.id).where(
                Tenant.slug == CRM_OWNER_SLUG,
                Tenant.deleted_at.is_(None),
            )
        )
        if row:
            return row
        return await self._db.scalar(
            select(Tenant.id).where(Tenant.deleted_at.is_(None)).limit(1)
        )

    def _owner_clause(self, user: User, column):
        if self._can_view_all(user):
            return True
        if user.tenant_id is None:
            return False
        return column == user.tenant_id

    async def _publish(self, owner_tenant_id: Optional[UUID], event_type: str, payload: dict) -> None:
        tid = str(owner_tenant_id) if owner_tenant_id else "platform"
        event = create_sales_crm_event(event_type, tid, payload)
        await ws_manager.publish_event("logistics_events", event)

    async def _notify_sales_team(
        self,
        *,
        owner_tenant_id: Optional[UUID],
        title: str,
        body: str,
        lead_id: Optional[UUID] = None,
        inquiry_id: Optional[UUID] = None,
    ) -> None:
        if not owner_tenant_id:
            return
        users = (
            await self._db.scalars(
                select(User).where(
                    User.tenant_id == owner_tenant_id,
                    User.role.in_(tuple(_PLATFORM_ROLES)),
                    User.is_active.is_(True),
                )
            )
        ).all()
        for u in users:
            self._db.add(
                SalesInAppNotification(
                    id=uuid4(),
                    owner_tenant_id=owner_tenant_id,
                    user_id=u.id,
                    lead_id=lead_id,
                    inquiry_id=inquiry_id,
                    title=title,
                    body=body,
                )
            )
        await self._db.flush()

    async def _record_activity(
        self,
        *,
        owner_tenant_id: Optional[UUID],
        activity_type: SalesActivityType,
        actor: Optional[User],
        lead_id: Optional[UUID] = None,
        inquiry_id: Optional[UUID] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> SalesActivity:
        row = SalesActivity(
            id=uuid4(),
            owner_tenant_id=owner_tenant_id,
            activity_type=activity_type,
            lead_id=lead_id,
            inquiry_id=inquiry_id,
            actor_user_id=actor.id if actor else None,
            details=details or {},
        )
        self._db.add(row)
        await self._db.flush()
        return row

    def _inquiry_row(self, row: SalesContactInquiry) -> dict[str, Any]:
        return {
            "id": str(row.id),
            "inquiry_type": row.inquiry_type.value,
            "status": row.status.value,
            "contact_name": row.contact_name,
            "company_name": row.company_name,
            "phone": row.phone,
            "email": row.email,
            "requested_plan": row.requested_plan,
            "message": row.message,
            "lead_source": row.lead_source.value,
            "assigned_to_user_id": str(row.assigned_to_user_id) if row.assigned_to_user_id else None,
            "lead_id": str(row.lead_id) if row.lead_id else None,
            "response_message": row.response_message,
            "responded_at": row.responded_at.isoformat() if row.responded_at else None,
            "created_at": row.created_at.isoformat(),
        }

    def _lead_row(self, row: SalesLead) -> dict[str, Any]:
        return {
            "id": str(row.id),
            "contact_name": row.contact_name,
            "company_name": row.company_name,
            "phone": row.phone,
            "email": row.email,
            "requested_plan": row.requested_plan,
            "billing_cycle": row.billing_cycle,
            "activation_status": row.activation_status.value if row.activation_status else None,
            "rejection_reason": row.rejection_reason,
            "message": row.message,
            "lead_source": row.lead_source.value,
            "status": row.status.value,
            "assigned_to_user_id": str(row.assigned_to_user_id) if row.assigned_to_user_id else None,
            "registration_tenant_id": str(row.registration_tenant_id) if row.registration_tenant_id else None,
            "converted_tenant_id": str(row.converted_tenant_id) if row.converted_tenant_id else None,
            "inquiry_id": str(row.inquiry_id) if row.inquiry_id else None,
            "approved_at": row.approved_at.isoformat() if row.approved_at else None,
            "last_contacted_at": row.last_contacted_at.isoformat() if row.last_contacted_at else None,
            "created_at": row.created_at.isoformat(),
        }

    async def submit_public_inquiry(
        self,
        *,
        inquiry_type: SalesInquiryType,
        contact_name: str,
        company_name: Optional[str],
        phone: Optional[str],
        email: str,
        requested_plan: Optional[str],
        message: str,
    ) -> SalesContactInquiry:
        owner_tenant_id = await self._resolve_owner_tenant_id()
        source_map = {
            SalesInquiryType.CONTACT_SALES: SalesLeadSource.CONTACT_SALES,
            SalesInquiryType.REQUEST_DEMO: SalesLeadSource.REQUEST_DEMO,
            SalesInquiryType.PRICING_INQUIRY: SalesLeadSource.PRICING_INQUIRY,
        }
        row = SalesContactInquiry(
            id=uuid4(),
            owner_tenant_id=owner_tenant_id,
            inquiry_type=inquiry_type,
            status=SalesInquiryStatus.NEW,
            contact_name=contact_name.strip(),
            company_name=company_name.strip() if company_name else None,
            phone=phone.strip() if phone else None,
            email=email.strip().lower(),
            requested_plan=requested_plan,
            message=message.strip(),
            lead_source=source_map[inquiry_type],
        )
        self._db.add(row)
        await self._db.flush()
        await self._record_activity(
            owner_tenant_id=owner_tenant_id,
            activity_type=SalesActivityType.INQUIRY_RECEIVED,
            actor=None,
            inquiry_id=row.id,
            details={"inquiry_type": inquiry_type.value, "email": row.email},
        )
        await self._notify_sales_team(
            owner_tenant_id=owner_tenant_id,
            title="New contact inquiry",
            body=f"{row.contact_name} ({row.inquiry_type.value})",
            inquiry_id=row.id,
        )
        await self._publish(
            owner_tenant_id,
            "sales_inquiry_received",
            {"inquiry_id": str(row.id), "inquiry_type": inquiry_type.value},
        )
        try:
            await send_email(
                row.email,
                "We received your inquiry — Sham Logistics",
                f"Hello {row.contact_name},\n\nThank you for contacting Sham Logistics. Our sales team will respond shortly.\n\n— Sham Logistics",
            )
        except Exception as exc:
            logger.warning("Inquiry confirmation email failed: %s", exc)
        await self._db.commit()
        return row

    async def create_registration_lead(
        self,
        *,
        tenant_id: UUID,
        contact_name: str,
        company_name: str,
        email: str,
        owner_tenant_id: Optional[UUID],
        phone: Optional[str] = None,
        requested_plan: Optional[str] = None,
        billing_cycle: Optional[str] = None,
        message: Optional[str] = None,
    ) -> SalesLead:
        from app.models.onboarding import ActivationStatus

        lead = SalesLead(
            id=uuid4(),
            owner_tenant_id=owner_tenant_id,
            contact_name=contact_name,
            company_name=company_name,
            phone=phone,
            email=email.lower(),
            requested_plan=requested_plan,
            billing_cycle=billing_cycle,
            lead_source=SalesLeadSource.REGISTRATION,
            status=SalesLeadStatus.NEW,
            activation_status=ActivationStatus.SUBMITTED,
            registration_tenant_id=tenant_id,
            message=message or "Company registration pending sales review",
        )
        self._db.add(lead)
        await self._db.flush()
        await self._record_activity(
            owner_tenant_id=owner_tenant_id,
            activity_type=SalesActivityType.REGISTRATION,
            actor=None,
            lead_id=lead.id,
            details={"registration_tenant_id": str(tenant_id)},
        )
        await self._notify_sales_team(
            owner_tenant_id=owner_tenant_id,
            title="New registration lead",
            body=f"{company_name} — pending activation",
            lead_id=lead.id,
        )
        await self._publish(
            owner_tenant_id,
            "sales_lead_created",
            {"lead_id": str(lead.id), "source": "registration"},
        )
        return lead

    async def dashboard(self, user: User) -> dict[str, Any]:
        owner_filter = [] if self._can_view_all(user) else [SalesContactInquiry.owner_tenant_id == user.tenant_id]
        lead_filter = [] if self._can_view_all(user) else [SalesLead.owner_tenant_id == user.tenant_id]

        new_inquiries = int(
            await self._db.scalar(
                select(func.count())
                .select_from(SalesContactInquiry)
                .where(SalesContactInquiry.status == SalesInquiryStatus.NEW, *owner_filter)
            )
            or 0
        )
        open_leads = int(
            await self._db.scalar(
                select(func.count())
                .select_from(SalesLead)
                .where(SalesLead.status.in_(_OPEN_LEAD_STATUSES), *lead_filter)
            )
            or 0
        )
        pending_activations = int(
            await self._db.scalar(
                select(func.count())
                .select_from(SalesLead)
                .where(
                    SalesLead.registration_tenant_id.isnot(None),
                    SalesLead.status.in_((SalesLeadStatus.NEW, SalesLeadStatus.QUALIFIED)),
                    *lead_filter,
                )
            )
            or 0
        )
        converted = int(
            await self._db.scalar(
                select(func.count())
                .select_from(SalesLead)
                .where(SalesLead.status == SalesLeadStatus.CONVERTED, *lead_filter)
            )
            or 0
        )
        recent_inquiries = (
            await self._db.scalars(
                select(SalesContactInquiry)
                .where(*owner_filter)
                .order_by(SalesContactInquiry.created_at.desc())
                .limit(5)
            )
        ).all()
        recent_leads = (
            await self._db.scalars(
                select(SalesLead).where(*lead_filter).order_by(SalesLead.created_at.desc()).limit(5)
            )
        ).all()
        return {
            "new_inquiries": new_inquiries,
            "open_leads": open_leads,
            "pending_activations": pending_activations,
            "converted_leads": converted,
            "recent_inquiries": [self._inquiry_row(i) for i in recent_inquiries],
            "recent_leads": [self._lead_row(l) for l in recent_leads],
        }

    async def list_inquiries(self, user: User, status_filter: Optional[SalesInquiryStatus] = None) -> dict[str, Any]:
        clauses = []
        if not self._can_view_all(user):
            clauses.append(SalesContactInquiry.owner_tenant_id == user.tenant_id)
        if status_filter:
            clauses.append(SalesContactInquiry.status == status_filter)
        rows = (
            await self._db.scalars(
                select(SalesContactInquiry)
                .where(*clauses)
                .order_by(SalesContactInquiry.created_at.desc())
            )
        ).all()
        return {"items": [self._inquiry_row(r) for r in rows], "total": len(rows)}

    async def list_leads(self, user: User, status_filter: Optional[SalesLeadStatus] = None) -> dict[str, Any]:
        clauses = []
        if not self._can_view_all(user):
            clauses.append(SalesLead.owner_tenant_id == user.tenant_id)
        if status_filter:
            clauses.append(SalesLead.status == status_filter)
        rows = (
            await self._db.scalars(
                select(SalesLead).where(*clauses).order_by(SalesLead.created_at.desc())
            )
        ).all()
        return {"items": [self._lead_row(r) for r in rows], "total": len(rows)}

    async def get_lead(self, user: User, lead_id: UUID) -> SalesLead:
        row = await self._db.scalar(select(SalesLead).where(SalesLead.id == lead_id))
        if not row:
            raise HTTPException(status_code=404, detail="Lead not found")
        if not self._can_view_all(user) and row.owner_tenant_id != user.tenant_id:
            raise HTTPException(status_code=404, detail="Lead not found")
        return row

    async def assign_lead(
        self,
        user: User,
        lead_id: UUID,
        assigned_to_user_id: UUID,
        audit_ctx: AuditContext,
    ) -> SalesLead:
        lead = await self.get_lead(user, lead_id)
        assignee = await self._db.scalar(select(User).where(User.id == assigned_to_user_id))
        if not assignee or not assignee.is_active:
            raise HTTPException(status_code=400, detail="Invalid assignee")
        lead.assigned_to_user_id = assigned_to_user_id
        if lead.status == SalesLeadStatus.NEW:
            lead.status = SalesLeadStatus.CONTACTED
        lead.last_contacted_at = datetime.now(timezone.utc)
        await self._record_activity(
            owner_tenant_id=lead.owner_tenant_id,
            activity_type=SalesActivityType.ASSIGNED,
            actor=user,
            lead_id=lead.id,
            details={"assigned_to_user_id": str(assigned_to_user_id)},
        )
        self._db.add(
            SalesInAppNotification(
                id=uuid4(),
                owner_tenant_id=lead.owner_tenant_id,
                user_id=assigned_to_user_id,
                lead_id=lead.id,
                title="Lead assigned to you",
                body=f"{lead.contact_name} — {lead.company_name or lead.email}",
            )
        )
        await self._db.commit()
        await self._publish(
            lead.owner_tenant_id,
            "sales_lead_assigned",
            {"lead_id": str(lead.id), "assigned_to_user_id": str(assigned_to_user_id)},
        )
        return lead

    async def _unique_tenant_slug(self, name: str) -> str:
        base = name.lower().replace(" ", "-").replace("_", "-")
        base = "".join(c if c.isalnum() or c == "-" else "" for c in base).strip("-") or "company"
        base = base[:80]
        suffix = 0
        while True:
            candidate = base if suffix == 0 else f"{base}-{suffix}"
            exists = await self._db.scalar(
                select(Tenant.id).where(Tenant.slug == candidate).limit(1)
            )
            if not exists:
                return candidate
            suffix += 1

    async def _provision_tenant_from_lead(self, lead: SalesLead) -> Tenant:
        """Create an active tenant record for sales/pricing leads (no self-registration)."""
        plan_key = (lead.requested_plan or "free").strip().lower()
        if plan_key not in ("free", "pro", "enterprise"):
            plan_key = "free"
        company = (lead.company_name or lead.contact_name or lead.email).strip()
        tenant = Tenant(
            id=uuid4(),
            name=company,
            slug=await self._unique_tenant_slug(company),
            plan=BillingPlan.FREE,
            is_active=True,
            max_shipments=100,
            max_users=5,
            ai_enabled=True,
            real_time_tracking=True,
            features={
                "activation_status": "approved",
                "requested_plan": plan_key,
                "billing_cycle": (lead.billing_cycle or "monthly").strip().lower(),
                "created_from_lead": str(lead.id),
            },
        )
        self._db.add(tenant)
        await self._db.flush()

        plan_row = await self._db.scalar(
            select(BillingPlanModel).where(BillingPlanModel.plan_type == BillingPlan.FREE)
        )
        if not plan_row:
            plan_row = BillingPlanModel(
                id=uuid4(),
                name="Free",
                plan_type=BillingPlan.FREE,
                price_monthly=0.0,
                price_yearly=0.0,
                max_shipments=100,
                max_users=5,
                max_ai_requests=10,
                features=["basic_tracking", "email_support"],
                is_active=True,
            )
            self._db.add(plan_row)
            await self._db.flush()

        from app.services.billing_service import billing_service

        billing_service.apply_plan_to_tenant(tenant, plan_key)
        plan_row = await self._db.scalar(
            select(BillingPlanModel).where(BillingPlanModel.plan_type == tenant.plan)
        )
        monthly = billing_service.PLAN_PRICES.get(plan_key, {}).get("monthly", 0) / 100
        sub = Subscription(
            id=uuid4(),
            tenant_id=tenant.id,
            plan_id=plan_row.id if plan_row else None,
            status=SubscriptionStatus.ACTIVE,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc),
            monthly_price=monthly,
            auto_renew=True,
            shipments_used=0,
            ai_requests_used=0,
        )
        self._db.add(sub)
        await self._db.flush()
        return tenant

    async def update_lead_status(
        self,
        user: User,
        lead_id: UUID,
        new_status: SalesLeadStatus,
        audit_ctx: AuditContext,
    ) -> SalesLead:
        if new_status == SalesLeadStatus.CONVERTED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Use approve-tenant to activate a company from this lead.",
            )
        if new_status == SalesLeadStatus.REJECTED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Use reject registration to reject a lead.",
            )
        lead = await self.get_lead(user, lead_id)
        old = lead.status
        lead.status = new_status
        if new_status == SalesLeadStatus.CONTACTED:
            lead.last_contacted_at = datetime.now(timezone.utc)
        await self._record_activity(
            owner_tenant_id=lead.owner_tenant_id,
            activity_type=SalesActivityType.STATUS_CHANGED,
            actor=user,
            lead_id=lead.id,
            details={"old_status": old.value, "new_status": new_status.value},
        )
        await self._db.commit()
        await self._publish(
            lead.owner_tenant_id,
            "sales_lead_status_changed",
            {"lead_id": str(lead.id), "status": new_status.value},
        )
        return lead

    async def add_lead_note(
        self,
        user: User,
        lead_id: UUID,
        body: str,
        is_internal: bool,
        audit_ctx: AuditContext,
    ) -> SalesLeadNote:
        lead = await self.get_lead(user, lead_id)
        note = SalesLeadNote(
            id=uuid4(),
            lead_id=lead.id,
            author_user_id=user.id,
            body=body.strip(),
            is_internal=is_internal,
        )
        self._db.add(note)
        await self._record_activity(
            owner_tenant_id=lead.owner_tenant_id,
            activity_type=SalesActivityType.NOTE_ADDED,
            actor=user,
            lead_id=lead.id,
            details={"note_id": str(note.id)},
        )
        await self._db.commit()
        return note

    async def list_lead_activity(self, user: User, lead_id: UUID) -> list[dict[str, Any]]:
        lead = await self.get_lead(user, lead_id)
        rows = (
            await self._db.scalars(
                select(SalesActivity)
                .where(SalesActivity.lead_id == lead.id)
                .order_by(SalesActivity.created_at.desc())
            )
        ).all()
        return [
            {
                "id": str(a.id),
                "activity_type": a.activity_type.value,
                "actor_user_id": str(a.actor_user_id) if a.actor_user_id else None,
                "details": a.details,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]

    async def respond_to_inquiry(
        self,
        user: User,
        inquiry_id: UUID,
        response_message: str,
        send_email: bool,
        audit_ctx: AuditContext,
    ) -> SalesContactInquiry:
        row = await self._db.scalar(
            select(SalesContactInquiry).where(SalesContactInquiry.id == inquiry_id)
        )
        if not row:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        if not self._can_view_all(user) and row.owner_tenant_id != user.tenant_id:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        row.response_message = response_message.strip()
        row.responded_at = datetime.now(timezone.utc)
        row.responded_by_user_id = user.id
        row.status = SalesInquiryStatus.RESPONDED
        await self._record_activity(
            owner_tenant_id=row.owner_tenant_id,
            activity_type=SalesActivityType.RESPONSE_SENT,
            actor=user,
            inquiry_id=row.id,
            details={"response_message": response_message[:200]},
        )
        if send_email:
            try:
                await send_email(
                    row.email,
                    "Reply from Sham Logistics Sales",
                    response_message,
                )
                await self._record_activity(
                    owner_tenant_id=row.owner_tenant_id,
                    activity_type=SalesActivityType.EMAIL_SENT,
                    actor=user,
                    inquiry_id=row.id,
                    details={"to": row.email},
                )
            except Exception as exc:
                logger.warning("Inquiry response email failed: %s", exc)
        await self._db.commit()
        await self._publish(
            row.owner_tenant_id,
            "sales_inquiry_responded",
            {"inquiry_id": str(row.id)},
        )
        return row

    async def convert_inquiry_to_lead(
        self,
        user: User,
        inquiry_id: UUID,
        audit_ctx: AuditContext,
    ) -> SalesLead:
        row = await self._db.scalar(
            select(SalesContactInquiry).where(SalesContactInquiry.id == inquiry_id)
        )
        if not row:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        if not self._can_view_all(user) and row.owner_tenant_id != user.tenant_id:
            raise HTTPException(status_code=404, detail="Inquiry not found")
        if row.lead_id:
            existing = await self._db.get(SalesLead, row.lead_id)
            if existing:
                return existing
        lead = SalesLead(
            id=uuid4(),
            owner_tenant_id=row.owner_tenant_id,
            contact_name=row.contact_name,
            company_name=row.company_name,
            phone=row.phone,
            email=row.email,
            requested_plan=row.requested_plan,
            message=row.message,
            lead_source=row.lead_source,
            status=SalesLeadStatus.NEW,
            inquiry_id=row.id,
        )
        self._db.add(lead)
        await self._db.flush()
        row.lead_id = lead.id
        await self._record_activity(
            owner_tenant_id=row.owner_tenant_id,
            activity_type=SalesActivityType.STATUS_CHANGED,
            actor=user,
            lead_id=lead.id,
            inquiry_id=row.id,
            details={"action": "converted_from_inquiry"},
        )
        await self._db.commit()
        return lead

    async def approve_tenant_activation(
        self,
        user: User,
        lead_id: UUID,
        audit_ctx: AuditContext,
    ) -> SalesLead:
        if user.role not in (UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN):
            raise HTTPException(status_code=403, detail="Super admin approval required")
        lead = await self.get_lead(user, lead_id)
        if lead.converted_tenant_id:
            tenant = await self._db.get(Tenant, lead.converted_tenant_id)
            if tenant and not tenant.is_active:
                tenant.is_active = True
                features = dict(tenant.features or {})
                features["activation_status"] = "approved"
                features.pop("pending_activation", None)
                tenant.features = features
                await self._db.commit()
            return lead

        if lead.registration_tenant_id:
            tenant = await self._db.get(Tenant, lead.registration_tenant_id)
            if not tenant:
                raise HTTPException(status_code=404, detail="Registration tenant not found")
        else:
            tenant = await self._provision_tenant_from_lead(lead)
            lead.registration_tenant_id = tenant.id
        tenant.is_active = True
        features = dict(tenant.features or {})
        sub = await self._db.scalar(
            select(Subscription).where(Subscription.tenant_id == tenant.id)
        )
        plan_key = (lead.requested_plan or "free").strip().lower()
        if plan_key in ("free", "pro", "enterprise"):
            from app.models.billing import BillingPlanModel
            from app.services.billing_service import billing_service

            billing_service.apply_plan_to_tenant(tenant, plan_key)
            plan_row = await self._db.scalar(
                select(BillingPlanModel).where(BillingPlanModel.plan_type == tenant.plan)
            )
            if plan_row and sub:
                sub.plan_id = plan_row.id
                sub.monthly_price = billing_service.PLAN_PRICES[plan_key]["monthly"] / 100
                sub.status = SubscriptionStatus.ACTIVE
        elif sub:
            sub.status = SubscriptionStatus.ACTIVE
        now = datetime.now(timezone.utc)
        lead.status = SalesLeadStatus.CONVERTED
        lead.converted_tenant_id = tenant.id
        lead.approved_at = now
        lead.approved_by_user_id = user.id
        from app.models.onboarding import ActivationStatus

        lead.activation_status = ActivationStatus.APPROVED
        features["activation_status"] = "approved"
        features.pop("pending_activation", None)
        tenant.features = features
        await self._record_activity(
            owner_tenant_id=lead.owner_tenant_id,
            activity_type=SalesActivityType.TENANT_APPROVED,
            actor=user,
            lead_id=lead.id,
            details={"tenant_id": str(tenant.id)},
        )
        await self._audit.log_security_event(
            AuditEvent.TENANT_ACTIVATED,
            entity_type=AuditEntityType.SYSTEM,
            entity_id=tenant.id,
            tenant_id=tenant.id,
            new_values={"approved_via_lead": str(lead.id), "tenant_id": str(tenant.id)},
            audit_ctx=audit_ctx,
        )
        await self._db.commit()
        await self._publish(
            lead.owner_tenant_id,
            "sales_tenant_approved",
            {"lead_id": str(lead.id), "tenant_id": str(tenant.id)},
        )
        try:
            await send_email(
                lead.email,
                "Your Sham Logistics account is active",
                f"Hello {lead.contact_name},\n\nYour organization account has been approved. You can now sign in and start using Sham Logistics.\n\n— Sham Logistics",
            )
        except Exception as exc:
            logger.warning("Activation email failed: %s", exc)
        return lead

    async def submit_for_admin_approval(
        self,
        user: User,
        lead_id: UUID,
        audit_ctx: AuditContext,
    ) -> SalesLead:
        lead = await self.get_lead(user, lead_id)
        if not lead.registration_tenant_id:
            raise HTTPException(status_code=400, detail="Not a registration lead")
        from app.models.onboarding import ActivationStatus

        lead.status = SalesLeadStatus.QUALIFIED
        lead.activation_status = ActivationStatus.PENDING_ADMIN
        tenant = await self._db.get(Tenant, lead.registration_tenant_id)
        if tenant:
            features = dict(tenant.features or {})
            features["activation_status"] = "pending_admin"
            tenant.features = features
        await self._record_activity(
            owner_tenant_id=lead.owner_tenant_id,
            activity_type=SalesActivityType.STATUS_CHANGED,
            actor=user,
            lead_id=lead.id,
            details={"activation_status": "pending_admin"},
        )
        await self._db.commit()
        return lead

    async def reject_registration_lead(
        self,
        user: User,
        lead_id: UUID,
        reason: str,
        audit_ctx: AuditContext,
    ) -> SalesLead:
        if user.role not in (UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN):
            raise HTTPException(status_code=403, detail="Platform operator required")
        lead = await self.get_lead(user, lead_id)
        from app.models.onboarding import ActivationStatus

        lead.status = SalesLeadStatus.REJECTED
        lead.activation_status = ActivationStatus.REJECTED
        lead.rejection_reason = reason
        if lead.registration_tenant_id:
            tenant = await self._db.get(Tenant, lead.registration_tenant_id)
            if tenant:
                features = dict(tenant.features or {})
                features["activation_status"] = "rejected"
                features["rejection_reason"] = reason
                tenant.features = features
        await self._record_activity(
            owner_tenant_id=lead.owner_tenant_id,
            activity_type=SalesActivityType.STATUS_CHANGED,
            actor=user,
            lead_id=lead.id,
            details={"action": "rejected", "reason": reason},
        )
        await self._audit.log_security_event(
            AuditEvent.TENANT_DEACTIVATED,
            entity_type=AuditEntityType.SYSTEM,
            entity_id=lead.registration_tenant_id,
            tenant_id=lead.registration_tenant_id,
            new_values={"reason": reason, "lead_id": str(lead.id)},
            audit_ctx=audit_ctx,
        )
        await self._db.commit()
        return lead

    async def list_notifications(self, user: User) -> dict[str, Any]:
        rows = (
            await self._db.scalars(
                select(SalesInAppNotification)
                .where(SalesInAppNotification.user_id == user.id)
                .order_by(SalesInAppNotification.created_at.desc())
                .limit(50)
            )
        ).all()
        unread = sum(1 for r in rows if not r.is_read)
        return {
            "items": [
                {
                    "id": str(r.id),
                    "title": r.title,
                    "body": r.body,
                    "is_read": r.is_read,
                    "lead_id": str(r.lead_id) if r.lead_id else None,
                    "inquiry_id": str(r.inquiry_id) if r.inquiry_id else None,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ],
            "total": len(rows),
            "unread": unread,
        }

    async def mark_notification_read(self, user: User, notification_id: UUID) -> None:
        row = await self._db.scalar(
            select(SalesInAppNotification).where(
                SalesInAppNotification.id == notification_id,
                SalesInAppNotification.user_id == user.id,
            )
        )
        if row:
            row.is_read = True
            await self._db.commit()

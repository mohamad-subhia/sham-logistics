"""Sales CRM API (Phase 15)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_user,
    require_platform_manage_crm,
    require_platform_respond_contact,
)
from app.core.database import get_db
from app.models.sales_crm import SalesInquiryStatus, SalesLeadStatus
from app.models.user import User, UserRole
from app.schemas.sales_crm import (
    ActivityListResponse,
    ActivityResponse,
    InquiryListResponse,
    InquiryRespondRequest,
    InquiryResponse,
    LeadAssignRequest,
    LeadListResponse,
    LeadNoteCreate,
    LeadNoteResponse,
    LeadResponse,
    LeadStatusUpdate,
    SalesDashboardResponse,
    SalesNotificationListResponse,
    SalesNotificationResponse,
)
from app.schemas.onboarding import LeadRejectRequest
from app.services.audit_service import audit_context_from_request
from app.services.sales_crm_service import SalesCrmService

router = APIRouter()

require_manage_leads = require_platform_manage_crm
require_respond_contact = require_platform_respond_contact


@router.get("/dashboard", response_model=SalesDashboardResponse)
async def sales_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    data = await svc.dashboard(current_user)
    return SalesDashboardResponse(**data)


@router.get("/inquiries", response_model=InquiryListResponse)
async def list_inquiries(
    status_filter: Optional[SalesInquiryStatus] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_respond_contact),
):
    svc = SalesCrmService(db)
    data = await svc.list_inquiries(current_user, status_filter=status_filter)
    return InquiryListResponse(
        items=[InquiryResponse(**i) for i in data["items"]],
        total=data["total"],
    )


@router.get("/leads", response_model=LeadListResponse)
async def list_leads(
    status_filter: Optional[SalesLeadStatus] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    data = await svc.list_leads(current_user, status_filter=status_filter)
    return LeadListResponse(
        items=[LeadResponse(**i) for i in data["items"]],
        total=data["total"],
    )


@router.get("/leads/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    lead = await svc.get_lead(current_user, lead_id)
    return LeadResponse(**svc._lead_row(lead))


@router.patch("/leads/{lead_id}/assign", response_model=LeadResponse)
async def assign_lead(
    lead_id: UUID,
    body: LeadAssignRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    lead = await svc.assign_lead(
        current_user, lead_id, body.assigned_to_user_id, audit_ctx
    )
    return LeadResponse(**svc._lead_row(lead))


@router.patch("/leads/{lead_id}/status", response_model=LeadResponse)
async def update_lead_status(
    lead_id: UUID,
    body: LeadStatusUpdate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    lead = await svc.update_lead_status(current_user, lead_id, body.status, audit_ctx)
    return LeadResponse(**svc._lead_row(lead))


@router.post(
    "/leads/{lead_id}/notes",
    response_model=LeadNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_lead_note(
    lead_id: UUID,
    body: LeadNoteCreate,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    note = await svc.add_lead_note(
        current_user, lead_id, body.body, body.is_internal, audit_ctx
    )
    return LeadNoteResponse(
        id=str(note.id),
        body=note.body,
        is_internal=note.is_internal,
        author_user_id=str(note.author_user_id) if note.author_user_id else None,
        created_at=note.created_at.isoformat(),
    )


@router.get("/leads/{lead_id}/activity", response_model=ActivityListResponse)
async def lead_activity(
    lead_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    items = await svc.list_lead_activity(current_user, lead_id)
    return ActivityListResponse(
        items=[ActivityResponse(**i) for i in items],
        total=len(items),
    )


@router.post("/inquiries/{inquiry_id}/respond", response_model=InquiryResponse)
async def respond_inquiry(
    inquiry_id: UUID,
    body: InquiryRespondRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_respond_contact),
):
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    row = await svc.respond_to_inquiry(
        current_user,
        inquiry_id,
        body.response_message,
        body.send_email,
        audit_ctx,
    )
    return InquiryResponse(**svc._inquiry_row(row))


@router.post("/inquiries/{inquiry_id}/convert", response_model=LeadResponse)
async def convert_inquiry(
    inquiry_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    lead = await svc.convert_inquiry_to_lead(current_user, inquiry_id, audit_ctx)
    return LeadResponse(**svc._lead_row(lead))


@router.post("/leads/{lead_id}/submit-for-admin", response_model=LeadResponse)
async def submit_lead_for_admin(
    lead_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    lead = await svc.submit_for_admin_approval(current_user, lead_id, audit_ctx)
    return LeadResponse(**svc._lead_row(lead))


@router.post("/leads/{lead_id}/reject", response_model=LeadResponse)
async def reject_registration_lead(
    lead_id: UUID,
    body: LeadRejectRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN):
        raise HTTPException(status_code=403, detail="Platform operator required")
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    lead = await svc.reject_registration_lead(current_user, lead_id, body.reason, audit_ctx)
    return LeadResponse(**svc._lead_row(lead))


@router.post("/leads/{lead_id}/approve-tenant", response_model=LeadResponse)
async def approve_tenant_from_lead(
    lead_id: UUID,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.PLATFORM_ADMIN):
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Platform operator approval required")
    svc = SalesCrmService(db)
    audit_ctx = audit_context_from_request(current_user, http_request)
    lead = await svc.approve_tenant_activation(current_user, lead_id, audit_ctx)
    return LeadResponse(**svc._lead_row(lead))


@router.get("/notifications", response_model=SalesNotificationListResponse)
async def list_sales_notifications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    data = await svc.list_notifications(current_user)
    return SalesNotificationListResponse(
        items=[SalesNotificationResponse(**i) for i in data["items"]],
        total=data["total"],
        unread=data["unread"],
    )


@router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_manage_leads),
):
    svc = SalesCrmService(db)
    await svc.mark_notification_read(current_user, notification_id)
    return {"ok": True}

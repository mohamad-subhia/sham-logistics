"""Sales CRM API schemas (Phase 15)."""

from __future__ import annotations

from typing import Any, List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models.sales_crm import (
    SalesInquiryType,
    SalesLeadSource,
    SalesLeadStatus,
)


class PublicContactRequest(BaseModel):
    inquiry_type: SalesInquiryType
    contact_name: str = Field(..., min_length=2, max_length=255)
    company_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=32)
    email: EmailStr
    requested_plan: Optional[str] = Field(None, max_length=64)
    message: str = Field(..., min_length=3, max_length=4000)


class PublicContactResponse(BaseModel):
    id: str
    inquiry_type: str
    status: str
    message: str = "Thank you — our sales team will contact you shortly."


class InquiryResponse(BaseModel):
    id: str
    inquiry_type: str
    status: str
    contact_name: str
    company_name: Optional[str] = None
    phone: Optional[str] = None
    email: str
    requested_plan: Optional[str] = None
    message: str
    lead_source: str
    assigned_to_user_id: Optional[str] = None
    lead_id: Optional[str] = None
    response_message: Optional[str] = None
    responded_at: Optional[str] = None
    created_at: str


class InquiryListResponse(BaseModel):
    items: List[InquiryResponse]
    total: int


class LeadResponse(BaseModel):
    id: str
    contact_name: str
    company_name: Optional[str] = None
    phone: Optional[str] = None
    email: str
    requested_plan: Optional[str] = None
    billing_cycle: Optional[str] = None
    activation_status: Optional[str] = None
    rejection_reason: Optional[str] = None
    message: Optional[str] = None
    lead_source: str
    status: str
    assigned_to_user_id: Optional[str] = None
    registration_tenant_id: Optional[str] = None
    converted_tenant_id: Optional[str] = None
    inquiry_id: Optional[str] = None
    approved_at: Optional[str] = None
    last_contacted_at: Optional[str] = None
    created_at: str


class LeadListResponse(BaseModel):
    items: List[LeadResponse]
    total: int


class LeadAssignRequest(BaseModel):
    assigned_to_user_id: UUID


class LeadStatusUpdate(BaseModel):
    status: SalesLeadStatus


class LeadNoteCreate(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    is_internal: bool = True


class LeadNoteResponse(BaseModel):
    id: str
    body: str
    is_internal: bool
    author_user_id: Optional[str] = None
    created_at: str


class InquiryRespondRequest(BaseModel):
    response_message: str = Field(..., min_length=3, max_length=4000)
    send_email: bool = True


class SalesDashboardResponse(BaseModel):
    new_inquiries: int
    open_leads: int
    pending_activations: int
    converted_leads: int
    recent_inquiries: List[dict[str, Any]]
    recent_leads: List[dict[str, Any]]


class ActivityResponse(BaseModel):
    id: str
    activity_type: str
    actor_user_id: Optional[str] = None
    details: Optional[dict[str, Any]] = None
    created_at: str


class ActivityListResponse(BaseModel):
    items: List[ActivityResponse]
    total: int


class SalesNotificationResponse(BaseModel):
    id: str
    title: str
    body: str
    is_read: bool
    lead_id: Optional[str] = None
    inquiry_id: Optional[str] = None
    created_at: str


class SalesNotificationListResponse(BaseModel):
    items: List[SalesNotificationResponse]
    total: int
    unread: int


class LeadCreateRequest(BaseModel):
    contact_name: str = Field(..., min_length=2, max_length=255)
    company_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=32)
    email: EmailStr
    requested_plan: Optional[str] = Field(None, max_length=64)
    message: Optional[str] = Field(None, max_length=4000)
    lead_source: SalesLeadSource = SalesLeadSource.MANUAL

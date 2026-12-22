"""Onboarding API schemas (Phase 16)."""

from pydantic import BaseModel, Field
from typing import Optional


class ActivationStatusResponse(BaseModel):
    pending_activation: bool
    activation_status: Optional[str] = None
    requested_plan: Optional[str] = None
    billing_cycle: Optional[str] = None
    rejection_reason: Optional[str] = None
    subscription_status: Optional[str] = None
    documents_count: int = 0
    lead_status: Optional[str] = None


class OnboardingDocumentResponse(BaseModel):
    id: str
    file_name: str
    content_type: Optional[str] = None
    file_size: int
    created_at: str


class LeadRejectRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)

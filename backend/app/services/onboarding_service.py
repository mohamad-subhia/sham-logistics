"""Onboarding document storage and activation status (Phase 16)."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.onboarding import ActivationStatus, OnboardingDocument
from app.models.sales_crm import SalesLead, SalesLeadSource
from app.models.tenant import Tenant
from app.models.user import User

logger = logging.getLogger(__name__)

UPLOAD_ROOT = Path(os.environ.get("ONBOARDING_UPLOAD_DIR", "uploads/onboarding"))
MAX_FILE_BYTES = 10 * 1024 * 1024
ALLOWED_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class OnboardingService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_registration_lead(self, tenant_id: UUID) -> Optional[SalesLead]:
        return await self._db.scalar(
            select(SalesLead)
            .where(
                SalesLead.registration_tenant_id == tenant_id,
                SalesLead.lead_source == SalesLeadSource.REGISTRATION,
            )
            .order_by(SalesLead.created_at.desc())
            .limit(1)
        )

    async def activation_status_for_user(self, user: User) -> dict[str, Any]:
        if not user.tenant_id:
            return {"pending_activation": False, "activation_status": None}
        tenant = await self._db.get(Tenant, user.tenant_id)
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        lead = await self.get_registration_lead(user.tenant_id)
        features = dict(tenant.features or {})
        docs = (
            await self._db.scalars(
                select(OnboardingDocument).where(
                    OnboardingDocument.tenant_id == user.tenant_id,
                    OnboardingDocument.deleted_at.is_(None),
                )
            )
        ).all()
        sub_status = None
        from app.models.billing import Subscription

        sub = await self._db.scalar(
            select(Subscription).where(Subscription.tenant_id == user.tenant_id)
        )
        if sub:
            sub_status = sub.status.value

        pending = not tenant.is_active or features.get("pending_activation")
        activation = (
            lead.activation_status.value
            if lead and lead.activation_status
            else features.get("activation_status", "submitted")
        )
        return {
            "pending_activation": bool(pending),
            "activation_status": activation,
            "requested_plan": lead.requested_plan if lead else features.get("requested_plan"),
            "billing_cycle": lead.billing_cycle if lead else features.get("billing_cycle"),
            "rejection_reason": lead.rejection_reason if lead else None,
            "subscription_status": sub_status,
            "documents_count": len(docs),
            "lead_status": lead.status.value if lead else None,
        }

    async def save_document(
        self,
        user: User,
        file: UploadFile,
    ) -> OnboardingDocument:
        if not user.tenant_id:
            raise HTTPException(status_code=403, detail="Organization context required")
        tenant = await self._db.get(Tenant, user.tenant_id)
        if not tenant or tenant.is_active:
            raise HTTPException(status_code=400, detail="Document upload only during onboarding")

        content_type = file.content_type or "application/octet-stream"
        if content_type not in ALLOWED_TYPES:
            raise HTTPException(status_code=400, detail="Unsupported file type")

        data = await file.read()
        if len(data) > MAX_FILE_BYTES:
            raise HTTPException(status_code=400, detail="File too large (max 10MB)")

        lead = await self.get_registration_lead(user.tenant_id)
        tenant_dir = UPLOAD_ROOT / str(user.tenant_id)
        tenant_dir.mkdir(parents=True, exist_ok=True)
        safe_name = (file.filename or "document").replace("..", "").replace("/", "_")[:200]
        storage_key = f"{user.tenant_id}/{uuid4().hex}_{safe_name}"
        dest = UPLOAD_ROOT / storage_key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)

        row = OnboardingDocument(
            id=uuid4(),
            tenant_id=user.tenant_id,
            lead_id=lead.id if lead else None,
            uploaded_by_user_id=user.id,
            file_name=safe_name,
            content_type=content_type,
            file_size=len(data),
            storage_key=storage_key,
        )
        self._db.add(row)
        if lead and lead.activation_status == ActivationStatus.SUBMITTED:
            lead.activation_status = ActivationStatus.SALES_REVIEW
        await self._db.flush()
        return row

    async def list_documents(self, tenant_id: UUID) -> list[OnboardingDocument]:
        return list(
            await self._db.scalars(
                select(OnboardingDocument).where(
                    OnboardingDocument.tenant_id == tenant_id,
                    OnboardingDocument.deleted_at.is_(None),
                )
            )
        )

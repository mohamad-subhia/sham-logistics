"""Authenticated file uploads and CDN proxy for Cloudflare R2."""

from __future__ import annotations

import logging
import uuid
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_tenant,
    get_current_user,
    get_db,
    get_tenant_id_from_user,
    require_role,
)
from app.core.config import settings
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.schemas.stored_file import (
    FileAccessResponse,
    FileVersionListResponse,
    FileVersionResponse,
    StoredFileListResponse,
    StoredFileResponse,
    UploadSessionCompleteResponse,
    UploadSessionCreateRequest,
    UploadSessionResponse,
)
from app.services import file_orchestration_service, stored_file_service
from app.services.shipment_service import ShipmentService
from app.services.storage.direct_upload_service import direct_upload_service
from app.services.storage.file_storage_service import FileType, file_storage
from app.services.storage.image_pipeline import is_processable_image
from app.services.storage.signed_url_service import signed_url_service
from app.services.storage.storage_paths import requires_signed_access

logger = logging.getLogger(__name__)

router = APIRouter()

_TENANT_ADMIN_ROLES = (UserRole.ADMIN, UserRole.ORG_ADMIN)
_SHIPMENT_UPLOAD_ROLES = (
    UserRole.ADMIN,
    UserRole.ORG_ADMIN,
    UserRole.LOGISTICS_MANAGER,
    UserRole.DISPATCHER,
    UserRole.WAREHOUSE_MANAGER,
    UserRole.DRIVER,
)


def _to_response(row) -> StoredFileResponse:
    return StoredFileResponse.from_orm_row(row)


@router.get("/cdn/{storage_path:path}")
async def serve_cdn_proxy(storage_path: str):
    """Public CDN fallback when ``R2_PUBLIC_CDN_BASE_URL`` is not configured."""
    key = storage_path.lstrip("/")
    if not file_storage.is_public_key(key):
        raise HTTPException(status_code=403, detail="Forbidden")
    try:
        data, content_type = file_storage.get_object_bytes(key)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Not found")
    except Exception as exc:
        logger.exception("CDN proxy read failed: %s", exc)
        raise HTTPException(status_code=502, detail="Storage unavailable")
    return Response(
        content=data,
        media_type=content_type,
        headers={"Cache-Control": settings.R2_CACHE_CONTROL_IMMUTABLE},
    )


@router.post("/upload-sessions", response_model=UploadSessionResponse)
async def create_upload_session(
    body: UploadSessionCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Issue a presigned PUT URL for direct browser → R2 upload."""
    if not settings.R2_ENABLE_DIRECT_UPLOAD:
        raise HTTPException(status_code=501, detail="Direct upload disabled")
    try:
        file_type = FileType(body.file_type)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid file_type")
    session, put_url, fields = await direct_upload_service.create_session(
        db,
        current_user,
        tenant_id=tenant_id,
        file_type=file_type,
        content_type=body.content_type,
        original_filename=body.original_filename,
        shipment_id=body.shipment_id,
    )
    await db.commit()
    return UploadSessionResponse(
        session_id=session.id,
        upload_url=put_url,
        method=fields["method"],
        headers=fields["headers"],
        storage_key=session.storage_key,
        pending_file_id=session.pending_file_id,
        expires_at=session.expires_at,
    )


@router.post(
    "/upload-sessions/{session_id}/complete",
    response_model=UploadSessionCompleteResponse,
)
async def complete_upload_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Confirm R2 upload, run image pipeline, persist metadata + version."""
    session = await direct_upload_service.get_session(db, session_id, tenant_id)
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    await direct_upload_service.assert_session_valid(session)
    stored = await file_orchestration_service.complete_upload_session(
        db, session, current_user
    )
    if stored.file_type == FileType.PROFILE_IMAGE.value:
        from app.services.file_orchestration_service import user_avatar_cdn_url

        current_user.avatar_url = user_avatar_cdn_url(stored)
    if stored.file_type == FileType.COMPANY_LOGO.value:
        tenant = await db.get(Tenant, tenant_id)
        if tenant:
            from app.services.file_orchestration_service import user_avatar_cdn_url

            tenant.logo_url = user_avatar_cdn_url(stored)
    await db.commit()
    await db.refresh(stored)
    return UploadSessionCompleteResponse(file=_to_response(stored))


async def _upload_and_record(
    db: AsyncSession,
    file: UploadFile,
    file_type: FileType,
    *,
    user: User,
    tenant_id: UUID,
    user_id: UUID | None = None,
    company_id: UUID | None = None,
    shipment_id: UUID | None = None,
) -> StoredFileResponse:
    content_type = (file.content_type or "application/octet-stream").split(";")[0]
    data, content_type = await file_storage.read_upload(file, file_type)

    if is_processable_image(content_type):
        if file_type == FileType.PROFILE_IMAGE:
            image_entity_id = user_id or user.id
        elif file_type == FileType.COMPANY_LOGO:
            image_entity_id = company_id or tenant_id
        else:
            image_entity_id = uuid.uuid4()
        stored, _version = await file_orchestration_service.ingest_image_upload(
            db,
            tenant_id=tenant_id,
            user=user,
            file_type=file_type,
            data=data,
            content_type=content_type,
            original_filename=file.filename,
            image_entity_id=image_entity_id,
            user_id=user_id,
            company_id=company_id,
            shipment_id=shipment_id,
        )
        await db.flush()
        await db.refresh(stored)
        return _to_response(stored)

    is_public = not requires_signed_access(file_type)
    ext = file_storage._ext_for(content_type, file.filename)
    storage_key = file_storage.build_storage_key(
        file_type,
        user_id=user_id,
        company_id=company_id or tenant_id,
        shipment_id=shipment_id,
        tenant_id=tenant_id,
        ext=ext,
        original_filename=file.filename,
    )
    await file_storage.put_bytes(
        storage_key,
        data,
        content_type,
        immutable=is_public,
        private=not is_public,
    )
    file_url = (
        file_storage.cdn_public_url(storage_key)
        if is_public
        else f"signed://{storage_key}"
    )
    size = len(data)
    row = await stored_file_service.create_stored_file(
        db,
        tenant_id=tenant_id,
        storage_key=storage_key,
        file_url=file_url,
        file_type=file_type,
        content_type=content_type,
        file_size=size,
        user_id=user_id,
        company_id=company_id,
        shipment_id=shipment_id,
        original_filename=file.filename,
        is_public=is_public,
    )
    await db.flush()
    await db.refresh(row)
    return _to_response(row)


@router.post("/profile", response_model=StoredFileResponse)
async def upload_profile_image(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload or replace the current user's profile image."""
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Profile upload requires an organization membership",
        )
    resp = await _upload_and_record(
        db,
        file,
        FileType.PROFILE_IMAGE,
        user=current_user,
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
    )
    from app.models.stored_file import StoredFile
    from app.services.file_orchestration_service import user_avatar_cdn_url

    stored = await db.get(StoredFile, resp.id)
    if stored:
        current_user.avatar_url = user_avatar_cdn_url(stored)
    await db.commit()
    return resp


@router.post("/company-logo", response_model=StoredFileResponse)
async def upload_company_logo(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_TENANT_ADMIN_ROLES)),
    tenant: Tenant = Depends(get_current_tenant),
):
    """Upload tenant company logo to R2 and update ``tenants.logo_url``."""
    prefix = f"companies/{tenant.id}/logo"
    await stored_file_service.delete_by_storage_key_prefix(db, tenant.id, prefix)

    resp = await _upload_and_record(
        db,
        file,
        FileType.COMPANY_LOGO,
        user=current_user,
        tenant_id=tenant.id,
        company_id=tenant.id,
    )
    keys = resp.variant_keys or {}
    tenant.logo_url = file_storage.cdn_public_url(
        keys.get("medium", resp.storage_key)
    )
    await db.commit()
    return resp


@router.post("/shipments/{shipment_id}/images", response_model=StoredFileResponse)
async def upload_shipment_image(
    shipment_id: UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_SHIPMENT_UPLOAD_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    shipment_svc = ShipmentService(db)
    shipment = await shipment_svc.get_shipment(shipment_id, tenant_id)
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    resp = await _upload_and_record(
        db,
        file,
        FileType.SHIPMENT_IMAGE,
        user=current_user,
        tenant_id=tenant_id,
        user_id=current_user.id,
        shipment_id=shipment_id,
    )
    await db.commit()
    return resp


@router.get("/shipments/{shipment_id}/images", response_model=StoredFileListResponse)
async def list_shipment_images(
    shipment_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    shipment_svc = ShipmentService(db)
    shipment = await shipment_svc.get_shipment(shipment_id, tenant_id)
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    rows = await stored_file_service.list_shipment_files(
        db,
        tenant_id=tenant_id,
        shipment_id=shipment_id,
        file_type=FileType.SHIPMENT_IMAGE,
    )
    return StoredFileListResponse(
        items=[_to_response(r) for r in rows],
        total=len(rows),
    )


@router.post("/products", response_model=StoredFileResponse)
async def upload_product_image(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_SHIPMENT_UPLOAD_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    resp = await _upload_and_record(
        db,
        file,
        FileType.PRODUCT_IMAGE,
        user=current_user,
        tenant_id=tenant_id,
        user_id=current_user.id,
    )
    await db.commit()
    return resp


@router.post("/videos", response_model=StoredFileResponse)
async def upload_video(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_SHIPMENT_UPLOAD_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    resp = await _upload_and_record(
        db,
        file,
        FileType.VIDEO,
        user=current_user,
        tenant_id=tenant_id,
        user_id=current_user.id,
    )
    await db.commit()
    return resp


@router.post("/exports", response_model=StoredFileResponse)
async def upload_export_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_TENANT_ADMIN_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    resp = await _upload_and_record(
        db,
        file,
        FileType.EXPORT_DOCUMENT,
        user=current_user,
        tenant_id=tenant_id,
        user_id=current_user.id,
    )
    await db.commit()
    return resp


@router.get("/{file_id}", response_model=StoredFileResponse)
async def get_file_metadata(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    row = await stored_file_service.get_stored_file(db, file_id, tenant_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found")
    return _to_response(row)


@router.get("/{file_id}/access", response_model=FileAccessResponse)
async def get_file_access(
    file_id: UUID,
    variant: str = Query("medium", pattern="^(thumb|medium|original)$"),
    expires_in: int | None = Query(None, ge=300, le=900),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Signed GET URL (or immutable CDN for public logos) after permission check."""
    row = await stored_file_service.get_stored_file(db, file_id, tenant_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found")
    url, expiry, key = await signed_url_service.resolve_access_url(
        db,
        current_user,
        row,
        variant=variant,
        expires_in=expires_in,
        variant_keys=row.variant_keys,
    )
    return FileAccessResponse(
        url=url, expires_in=expiry, variant=variant, storage_key=key
    )


@router.get("/{file_id}/download")
async def download_private_file(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    """Legacy alias — returns signed URL for original variant."""
    row = await stored_file_service.get_stored_file(db, file_id, tenant_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found")
    url, expiry, _ = await signed_url_service.resolve_access_url(
        db,
        current_user,
        row,
        variant="original",
        variant_keys=row.variant_keys,
    )
    return {"url": url, "expires_in": expiry}


@router.get("/{file_id}/versions", response_model=FileVersionListResponse)
async def list_file_versions(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    row = await stored_file_service.get_stored_file(db, file_id, tenant_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found")
    from app.services.storage.access_policy import storage_access_policy, StorageAction

    await storage_access_policy.assert_file_access(
        db, current_user, row, StorageAction.READ
    )
    versions = await file_orchestration_service.list_versions(db, file_id)
    return FileVersionListResponse(
        items=[FileVersionResponse.model_validate(v) for v in versions],
        total=len(versions),
    )


@router.post("/{file_id}/versions/{version_id}/activate", response_model=StoredFileResponse)
async def activate_file_version(
    file_id: UUID,
    version_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_TENANT_ADMIN_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    row = await stored_file_service.get_stored_file(db, file_id, tenant_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found")
    versions = await file_orchestration_service.list_versions(db, file_id)
    target = next((v for v in versions if v.id == version_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Version not found")
    stored = await file_orchestration_service.activate_file_version(db, row, target)
    await db.commit()
    await db.refresh(stored)
    return _to_response(stored)


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(*_TENANT_ADMIN_ROLES)),
    tenant_id: UUID = Depends(get_tenant_id_from_user),
):
    row = await stored_file_service.get_stored_file(db, file_id, tenant_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found")
    try:
        await file_storage.delete_object(row.storage_key)
    except Exception as exc:
        logger.warning("R2 delete failed for %s: %s", row.storage_key, exc)
    await stored_file_service.delete_stored_file_row(db, row)
    await db.commit()

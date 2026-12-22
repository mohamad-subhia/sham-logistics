from fastapi import APIRouter, Depends, HTTPException, status, Request, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from uuid import uuid4, UUID
from datetime import datetime, timezone, timedelta
import logging
from app.core.database import get_db
from app.core.config import settings
from app.core.security import (
    verify_password,
    get_password_hash,
    verify_token,
)
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    RegisterPortalRequest,
    TokenResponse,
    RefreshTokenRequest,
    PasswordChangeRequest,
    LogoutRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    SessionInfoResponse,
    UserTokenInfo,
)
from app.schemas.user import UserResponse
from app.schemas.onboarding import ActivationStatusResponse, OnboardingDocumentResponse
from app.models.user import User, UserRole
from app.models.tenant import Tenant, BillingPlan
from app.models.billing import Subscription, SubscriptionStatus, BillingPlanModel
from app.api.deps import get_current_user
from app.services.customer_portal_links import link_matching_tenant_customers_for_portal
from app.services.auth_service import AuthService
from app.services.password_reset_service import PasswordResetService
from app.services.session_service import SessionService, parse_user_agent
from app.services.sales_crm_service import SalesCrmService
from app.audit.events import AuditEntityType, AuditEvent
from app.services.audit_logger_service import AuditLoggerService
from app.services.audit_service import AuditContext

logger = logging.getLogger(__name__)

_MAX_FAILED = 5
_LOCKOUT_MINUTES = 30

router = APIRouter(tags=["Authentication"])

_STAFF_EMAIL_BLOCKS_PORTAL_REGISTRATION = frozenset(
    {
        UserRole.SUPER_ADMIN,
        UserRole.ADMIN,
        UserRole.LOGISTICS_MANAGER,
        UserRole.DRIVER,
        UserRole.MANUFACTURER,
    }
)


async def _users_by_normalized_email(db: AsyncSession, email: str) -> list[User]:
    em = email.strip().lower()
    r = await db.execute(select(User).where(func.lower(User.email) == em))
    return list(r.scalars().all())


def _pick_login_account(users: list[User], password_plain: str) -> User | None:
    verified = [
        u for u in users if verify_password(password_plain, u.hashed_password)
    ]
    if not verified:
        return None
    portals = [
        u for u in verified
        if u.tenant_id is None and u.role == UserRole.CUSTOMER
    ]
    if portals:
        portals.sort(key=lambda u: str(u.id))
        return portals[0]
    verified.sort(key=lambda u: str(u.id))
    return verified[0]


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, http_request: Request, db: AsyncSession = Depends(get_db)):
    """
    User login endpoint.

    Args:
        request: Login credentials (email, password)
        db: Database session

    Returns:
        TokenResponse with access_token, refresh_token, and user info

    Raises:
        HTTPException: 401 for invalid credentials, 403 for inactive account
    """
    users_same = await _users_by_normalized_email(db, request.email)
    user = _pick_login_account(users_same, request.password)
    client_host = http_request.client.host if http_request.client else None
    ua = (http_request.headers.get("user-agent") or "")[:2000]

    if user is None:
        if len(users_same) == 1:
            u = users_same[0]
            u.failed_login_attempts = (u.failed_login_attempts or 0) + 1
            if u.failed_login_attempts >= _MAX_FAILED:
                u.locked_until = datetime.now(timezone.utc) + timedelta(
                    minutes=_LOCKOUT_MINUTES,
                )
            db.add(u)
            await db.commit()
            fail_ctx = AuditContext(
                actor_user_id=u.id,
                actor_role=u.role.value if u.role else None,
                ip_address=client_host,
                user_agent=ua,
            )
            audit = AuditLoggerService(db)
            await audit.log_security_event(
                AuditEvent.LOGIN_FAILED,
                entity_type=AuditEntityType.USER,
                entity_id=u.id,
                tenant_id=u.tenant_id,
                audit_ctx=fail_ctx,
            )
            await db.commit()
        else:
            fail_ctx = AuditContext(ip_address=client_host, user_agent=ua)
            audit = AuditLoggerService(db)
            await audit.log_security_event(
                AuditEvent.LOGIN_FAILED,
                entity_type=AuditEntityType.AUTH,
                audit_ctx=fail_ctx,
            )
            await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    now = datetime.now(timezone.utc)
    if user.locked_until and user.locked_until > now:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account temporarily locked. Try again later.",
        )
    if user.deleted_at:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not available.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login = datetime.now(timezone.utc)
    db.add(user)

    auth_svc = AuthService(db)
    access_token, refresh_token = await auth_svc.issue_tokens(
        user,
        ip_address=client_host,
        user_agent=ua,
        revoke_existing=False,
    )

    success_ctx = AuditContext(
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=client_host,
        user_agent=ua,
    )
    await AuditLoggerService(db).log_security_event(
        AuditEvent.LOGIN_SUCCESS,
        entity_type=AuditEntityType.USER,
        entity_id=user.id,
        tenant_id=user.tenant_id,
        audit_ctx=success_ctx,
    )

    await db.commit()

    pending_activation = False
    if user.tenant_id:
        tenant_row = await db.get(Tenant, user.tenant_id)
        if tenant_row and not tenant_row.is_active:
            pending_activation = True

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        pending_activation=pending_activation,
        user=UserTokenInfo(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            tenant_id=user.tenant_id,
            role=user.role.value,
            pending_activation=pending_activation,
        ),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    User registration endpoint. Creates new tenant and admin user.

    Args:
        request: Registration details
        db: Database session

    Returns:
        TokenResponse with access_token, refresh_token, and user info

    Raises:
        HTTPException: 400 if email already registered as portal or tenant admin.
    """
    existing = await _users_by_normalized_email(db, request.email)
    if any(u.tenant_id is None for u in existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered as a portal recipient.",
        )
    if any(u.role == UserRole.ADMIN for u in existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already belongs to another company administrator.",
        )

    try:
        # Create tenant with FREE plan
        plan_key = (request.requested_plan or "free").strip().lower()
        if plan_key not in ("free", "pro", "enterprise"):
            plan_key = "free"
        cycle = (request.billing_cycle or "monthly").strip().lower()
        if cycle not in ("monthly", "yearly"):
            cycle = "monthly"

        tenant = Tenant(
            id=uuid4(),
            name=request.company_name or request.full_name,
            slug=_generate_unique_slug(
                request.company_name or request.full_name
            ),
            plan=BillingPlan.FREE,
            is_active=False,
            max_shipments=100,
            max_users=5,
            ai_enabled=True,
            real_time_tracking=True,
            features={
                "pending_activation": True,
                "requested_plan": plan_key,
                "billing_cycle": cycle,
                "activation_status": "submitted",
            },
        )
        db.add(tenant)
        await db.flush()

        # Get or create FREE plan
        plan_result = await db.execute(
            select(BillingPlanModel).where(
                BillingPlanModel.plan_type == BillingPlan.FREE
            )
        )
        plan = plan_result.scalar_one_or_none()

        if not plan:
            # Create default FREE plan if doesn't exist
            plan = BillingPlanModel(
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
            db.add(plan)
            await db.flush()

        # Create subscription for tenant
        subscription = Subscription(
            id=uuid4(),
            tenant_id=tenant.id,
            plan_id=plan.id,
            status=SubscriptionStatus.TRIALING,
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
            monthly_price=0.0,
            auto_renew=True,
            shipments_used=0,
            ai_requests_used=0,
        )
        db.add(subscription)
        await db.flush()

        # Create admin user
        user = User(
            id=uuid4(),
            email=request.email,
            hashed_password=get_password_hash(request.password),
            full_name=request.full_name,
            role=UserRole.ADMIN,
            tenant_id=tenant.id,
            is_active=True,
            is_verified=False,
            last_login=datetime.now(timezone.utc),
        )
        db.add(user)
        await db.flush()

        crm = SalesCrmService(db)
        owner_tenant_id = await crm._resolve_owner_tenant_id()
        await crm.create_registration_lead(
            tenant_id=tenant.id,
            contact_name=request.full_name,
            company_name=request.company_name or request.full_name,
            email=request.email,
            phone=request.phone,
            requested_plan=plan_key,
            billing_cycle=cycle,
            message=request.message or "Company registration pending sales review",
            owner_tenant_id=owner_tenant_id,
        )

        auth_svc = AuthService(db)
        client_host = http_request.client.host if http_request.client else None
        ua = (http_request.headers.get("user-agent") or "")[:2000]
        access_token, refresh_token = await auth_svc.issue_tokens(
            user,
            ip_address=client_host,
            user_agent=ua,
            revoke_existing=False,
        )

        await db.commit()

        logger.info(f"New user registered: {user.email} for tenant: {tenant.id}")

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            pending_activation=True,
            user=UserTokenInfo(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                tenant_id=user.tenant_id,
                role=user.role.value,
                pending_activation=True,
            ),
        )

    except Exception as e:
        await db.rollback()
        logger.error(f"Registration error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed",
        )


@router.post(
    "/register/portal",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_portal_user(
    request: RegisterPortalRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Register as an end-recipient without creating a logistics company profile.
    After signup, shipments are linked automatically when carriers add a tenant
    customer with the same email, or via ``notification_email`` on shipments.
    """
    existing = await _users_by_normalized_email(db, request.email)
    if any(u.tenant_id is None for u in existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Portal recipient account already exists for this email.",
        )
    if any(u.role in _STAFF_EMAIL_BLOCKS_PORTAL_REGISTRATION for u in existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email is already used by a logistics team account.",
        )

    user = User(
        id=uuid4(),
        email=request.email.strip(),
        hashed_password=get_password_hash(request.password),
        full_name=request.full_name,
        role=UserRole.CUSTOMER,
        tenant_id=None,
        is_active=True,
        is_verified=False,
        last_login=datetime.now(timezone.utc),
    )

    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Portal recipient registration conflict for this email.",
        )

    await link_matching_tenant_customers_for_portal(db, user)

    auth_svc = AuthService(db)
    client_host = http_request.client.host if http_request.client else None
    ua = (http_request.headers.get("user-agent") or "")[:2000]
    access_token, refresh_token = await auth_svc.issue_tokens(
        user,
        ip_address=client_host,
        user_agent=ua,
        revoke_existing=False,
    )

    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserTokenInfo(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            tenant_id=user.tenant_id,
            role=user.role.value,
        ),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_access_token(request: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    """
    Refresh access token using refresh token (with token rotation).

    Args:
        request: RefreshTokenRequest with refresh token
        db: Database session

    Returns:
        TokenResponse with new access and refresh tokens

    Raises:
        HTTPException: 401 for invalid/expired refresh token
    """
    auth_svc = AuthService(db)
    rotated = await auth_svc.rotate_refresh(request.refresh_token)
    if not rotated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked",
        )

    user, access_token, new_refresh_token = rotated

    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserTokenInfo(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            tenant_id=user.tenant_id,
            role=user.role.value,
        ),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Logout endpoint. Invalidates refresh token.

    Args:
        current_user: Current authenticated user
        db: Database session

    Returns:
        204 No Content
    """
    auth_svc = AuthService(db)
    await auth_svc.revoke_all_sessions(current_user.id)
    current_user.refresh_token = None
    current_user.refresh_token_expires_at = None

    client_host = http_request.client.host if http_request.client else None
    ua = (http_request.headers.get("user-agent") or "")[:2000]
    logout_ctx = AuditContext(
        actor_user_id=current_user.id,
        actor_role=current_user.role.value,
        ip_address=client_host,
        user_agent=ua,
    )
    await AuditLoggerService(db).log_security_event(
        AuditEvent.LOGOUT,
        entity_type=AuditEntityType.USER,
        entity_id=current_user.id,
        tenant_id=current_user.tenant_id,
        audit_ctx=logout_ctx,
    )
    await db.commit()

    logger.info(f"User logged out: {current_user.email}")


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get current authenticated user's information.

    Args:
        current_user: Current authenticated user

    Returns:
        UserResponse with user details
    """
    pending_activation = False
    if current_user.tenant_id:
        tenant_row = await db.get(Tenant, current_user.tenant_id)
        if tenant_row and not tenant_row.is_active:
            pending_activation = True

    data = UserResponse.model_validate(current_user)
    data.pending_activation = pending_activation
    return data


@router.get("/activation-status", response_model=ActivationStatusResponse)
async def get_activation_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.services.onboarding_service import OnboardingService

    svc = OnboardingService(db)
    return ActivationStatusResponse(**await svc.activation_status_for_user(current_user))


@router.post("/onboarding/documents", response_model=OnboardingDocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_onboarding_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.services.onboarding_service import OnboardingService

    svc = OnboardingService(db)
    row = await svc.save_document(current_user, file)
    await db.commit()
    return OnboardingDocumentResponse(
        id=str(row.id),
        file_name=row.file_name,
        content_type=row.content_type,
        file_size=row.file_size,
        created_at=row.created_at.isoformat(),
    )


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    full_name: str | None = None,
    phone_number: str | None = None,
    avatar_url: str | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update current user's profile.

    Args:
        full_name: Updated full name
        phone_number: Updated phone number
        avatar_url: Updated avatar URL
        current_user: Current authenticated user
        db: Database session

    Returns:
        Updated UserResponse
    """
    if full_name:
        current_user.full_name = full_name
    if phone_number is not None:
        current_user.phone_number = phone_number
    if avatar_url is not None:
        current_user.avatar_url = avatar_url

    await db.commit()
    await db.refresh(current_user)

    return UserResponse.from_orm(current_user)


def _audit_ctx_from_request(http_request: Request, user: User | None = None) -> AuditContext:
    client_host = http_request.client.host if http_request.client else None
    ua = (http_request.headers.get("user-agent") or "")[:2000]
    return AuditContext(
        actor_user_id=user.id if user else None,
        actor_role=user.role.value if user else None,
        ip_address=client_host,
        user_agent=ua,
    )


def _session_id_from_request(http_request: Request) -> UUID | None:
    auth = http_request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        return None
    payload = verify_token(auth.split(" ", 1)[1].strip(), token_type="access")
    if not payload or not payload.get("sid"):
        return None
    try:
        return UUID(str(payload["sid"]))
    except ValueError:
        return None


@router.post("/forgot-password", status_code=status.HTTP_204_NO_CONTENT)
async def forgot_password(
    request: ForgotPasswordRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Request password reset email. Always 204 to prevent enumeration."""
    svc = PasswordResetService(db)
    if await svc.count_recent_requests(request.email, within_minutes=60) >= 5:
        return None

    dev_token = await svc.request_reset(request.email)
    from app.services.password_reset_service import _pick_reset_user

    u = await _pick_reset_user(db, request.email)
    if u:
        await AuditLoggerService(db).log_security_event(
            AuditEvent.PASSWORD_RESET_REQUESTED,
            entity_type=AuditEntityType.USER,
            entity_id=u.id,
            tenant_id=u.tenant_id,
            audit_ctx=_audit_ctx_from_request(http_request, u),
        )
        await db.commit()
    elif dev_token and settings.ENVIRONMENT == "development":
        logger.info("Dev reset token for %s: %s", request.email, dev_token)
    return None


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(
    request: ResetPasswordRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
):
    svc = PasswordResetService(db)
    ok = await svc.reset_password(request.token, request.new_password)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )
    # Find user via token hash for audit
    from app.services.password_reset_service import _hash_reset_token
    from app.models.password_reset_token import PasswordResetToken

    row = await db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == _hash_reset_token(request.token))
        .order_by(PasswordResetToken.used_at.desc())
        .limit(1)
    )
    if row:
        u = await db.get(User, row.user_id)
        if u:
            await AuditLoggerService(db).log_security_event(
                AuditEvent.PASSWORD_RESET_COMPLETED,
                entity_type=AuditEntityType.USER,
                entity_id=u.id,
                tenant_id=u.tenant_id,
                audit_ctx=_audit_ctx_from_request(http_request, u),
            )
    await db.commit()


@router.get("/sessions", response_model=list[SessionInfoResponse])
async def list_sessions(
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    current_sid = _session_id_from_request(http_request)
    svc = SessionService(db)
    rows = await svc.list_active_sessions(
        current_user.id, current_session_id=current_sid
    )
    out: list[SessionInfoResponse] = []
    for s in rows:
        device, browser = parse_user_agent(s.user_agent)
        out.append(
            SessionInfoResponse(
                id=s.id,
                device=device,
                browser=browser,
                ip_address=s.ip_address,
                last_seen_at=s.last_seen_at or s.created_at,
                created_at=s.created_at,
                is_current=current_sid is not None and s.id == current_sid,
                expires_at=s.expires_at,
            )
        )
    return out


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: UUID,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    svc = SessionService(db)
    ok = await svc.revoke_session(current_user.id, session_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    await AuditLoggerService(db).log_security_event(
        AuditEvent.SESSION_REVOKED,
        entity_type=AuditEntityType.AUTH,
        entity_id=session_id,
        tenant_id=current_user.tenant_id,
        audit_ctx=_audit_ctx_from_request(http_request, current_user),
    )
    await db.commit()


@router.post("/sessions/revoke-others", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_other_sessions(
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    current_sid = _session_id_from_request(http_request)
    svc = SessionService(db)
    count = await svc.revoke_all_except(current_user.id, keep_session_id=current_sid)
    await AuditLoggerService(db).log_security_event(
        AuditEvent.SESSIONS_REVOKED_ALL,
        entity_type=AuditEntityType.AUTH,
        tenant_id=current_user.tenant_id,
        audit_ctx=_audit_ctx_from_request(http_request, current_user),
        new_values={"revoked_count": count},
    )
    await db.commit()


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    request: PasswordChangeRequest,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Change current user's password.

    Args:
        request: PasswordChangeRequest with old and new passwords
        current_user: Current authenticated user
        db: Database session

    Returns:
        204 No Content

    Raises:
        HTTPException: 400 if old password incorrect
    """
    # Verify old password
    if not verify_password(request.old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect password",
        )

    # Update password
    current_user.hashed_password = get_password_hash(request.new_password)
    current_user.failed_login_attempts = 0
    current_user.locked_until = None

    auth_svc = AuthService(db)
    await auth_svc.revoke_all_sessions(current_user.id)
    current_user.refresh_token = None
    current_user.refresh_token_expires_at = None

    await AuditLoggerService(db).log_security_event(
        AuditEvent.PASSWORD_CHANGED,
        entity_type=AuditEntityType.USER,
        entity_id=current_user.id,
        tenant_id=current_user.tenant_id,
        audit_ctx=_audit_ctx_from_request(http_request, current_user),
    )
    await db.commit()

    logger.info(f"User changed password: {current_user.email}")


def _generate_unique_slug(name: str) -> str:
    """
    Generate a unique slug from a name.

    Args:
        name: Name to slugify

    Returns:
        Slugified name
    """
    slug = name.lower().replace(" ", "-").replace("_", "-")
    # Remove non-alphanumeric characters except hyphens
    slug = "".join(c if c.isalnum() or c == "-" else "" for c in slug)
    return slug

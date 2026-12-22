from sqlalchemy import Column, String, Boolean, ForeignKey, DateTime, Text, UniqueConstraint, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import enum
from app.models.base import BaseModel
from app.models.pg_enums import lowercase_pg_enum


class UserRole(str, enum.Enum):
    """User role enumeration."""
    SUPER_ADMIN = "super_admin"
    PLATFORM_ADMIN = "platform_admin"
    ADMIN = "admin"
    ORG_ADMIN = "org_admin"
    LOGISTICS_MANAGER = "logistics_manager"
    MANUFACTURER = "manufacturer"
    WAREHOUSE_MANAGER = "warehouse_manager"
    WAREHOUSE_STAFF = "warehouse_staff"
    DISPATCH_MANAGER = "dispatch_manager"
    DISPATCHER = "dispatcher"
    SALES_MANAGER = "sales_manager"
    SALES_AGENT = "sales_agent"
    DRIVER = "driver"
    CUSTOMER = "customer"


class User(BaseModel):
    """User model for authentication and authorization."""
    __tablename__ = "users"

    email = Column(String(255), nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(
        lowercase_pg_enum(UserRole, "userrole"),
        default=UserRole.CUSTOMER,
        nullable=False,
        index=True,
    )
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    is_verified = Column(Boolean, default=False, nullable=False)
    phone_number = Column(String(20), nullable=True)
    avatar_url = Column(String(500), nullable=True)
    last_login = Column(DateTime(timezone=True), nullable=True)
    refresh_token = Column(Text, nullable=True)  # Deprecated: use user_sessions.token_hash
    refresh_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships (portal recipient users leave tenant_id NULL)
    tenant = relationship(
        "Tenant",
        back_populates="users",
        foreign_keys=[tenant_id],
    )
    sessions = relationship(
        "UserSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    notifications = relationship("Notification", back_populates="user")
    audit_logs = relationship(
        "AuditLog",
        back_populates="actor",
        foreign_keys="AuditLog.actor_user_id",
    )
    password_reset_tokens = relationship(
        "PasswordResetToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    email_verification_tokens = relationship(
        "EmailVerificationToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    # Email must be unique per tenant (not globally unique) so two tenants can
    # each have an "admin@example.com" account.
    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email} role={self.role}>"

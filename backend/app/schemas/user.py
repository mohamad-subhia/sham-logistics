from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from app.models.user import UserRole


class UserBase(BaseModel):
    """Base user schema."""
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    phone_number: Optional[str] = Field(None, max_length=20)
    avatar_url: Optional[str] = Field(None, max_length=500)


class UserCreate(UserBase):
    """User creation schema."""
    password: str = Field(..., min_length=8)
    role: UserRole = Field(default=UserRole.CUSTOMER)
    tenant_id: UUID

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        """Validate password strength."""
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        return v


class UserUpdate(BaseModel):
    """User update schema."""
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    phone_number: Optional[str] = Field(None, max_length=20)
    avatar_url: Optional[str] = Field(None, max_length=500)


class UserResponse(UserBase):
    """User response schema."""

    id: UUID
    role: UserRole
    tenant_id: Optional[UUID] = None
    is_active: bool
    is_verified: bool
    pending_activation: bool = Field(
        default=False,
        description="True when tenant registration awaits sales/platform approval",
    )
    last_login: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    """User list response with pagination."""
    items: List[UserResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class UserDetailResponse(UserResponse):
    """Detailed user response with additional fields."""
    pass

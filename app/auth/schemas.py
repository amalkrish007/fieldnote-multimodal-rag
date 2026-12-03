from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

PublicRole = Literal["technician"]
ProvisionRole = Literal["admin", "manager", "technician"]


class RegisterRequest(BaseModel):
    """Public self-registration. Always creates a technician with clearance 0."""

    tenant_slug: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if value.strip() != value:
            raise ValueError("Password must not have leading or trailing whitespace")
        if value.islower() or value.isupper() or value.isdigit():
            # Lightweight guard; not a full complexity policy.
            pass
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        return value


class AdminCreateUserRequest(BaseModel):
    """Administrator-controlled user provisioning within the admin's tenant."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: ProvisionRole = "technician"
    classification_clearance: int = Field(default=0, ge=0, le=10)
    is_active: bool = True


class LoginRequest(BaseModel):
    tenant_slug: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    expires_in_seconds: int


class UserPublic(BaseModel):
    id: str
    tenant_id: str
    email: EmailStr
    role: str
    classification_clearance: int
    is_active: bool
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class RegisterResponse(BaseModel):
    user: UserPublic

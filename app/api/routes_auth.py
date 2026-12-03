from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_roles
from app.auth.schemas import (
    AdminCreateUserRequest,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserPublic,
)
from app.auth.service import AuthError, admin_create_user, authenticate_user, register_public_user
from app.db.models import Tenant, User
from app.db.session import get_db_session

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_public(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        tenant_id=user.tenant_id,
        email=user.email,
        role=user.role,
        classification_clearance=user.classification_clearance,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, session: Session = Depends(get_db_session)):
    """Public registration creates a technician with clearance 0.

    Privileged roles require bootstrap_admin.py or POST /auth/admin/users.
    """
    try:
        user = register_public_user(session, payload)
        session.commit()
        session.refresh(user)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None
    return RegisterResponse(user=_to_public(user))


@router.post("/admin/users", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def admin_provision_user(
    payload: AdminCreateUserRequest,
    admin: User = Depends(require_roles("admin")),
    session: Session = Depends(get_db_session),
):
    """Administrator-controlled provisioning inside the admin's own tenant only."""
    try:
        user = admin_create_user(session, admin, payload)
        session.commit()
        session.refresh(user)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None
    return RegisterResponse(user=_to_public(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: Session = Depends(get_db_session)):
    try:
        _user, token, expires_at = authenticate_user(session, payload)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None
    except RuntimeError:
        raise HTTPException(status_code=500, detail="Authentication is not configured") from None

    now = datetime.now(timezone.utc)
    if getattr(expires_at, "tzinfo", None) is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        expires_in_seconds=max(0, int((expires_at - now).total_seconds())),
    )


@router.get("/me", response_model=UserPublic)
def me(user: User = Depends(get_current_user)):
    return _to_public(user)


@router.get("/tenants/me")
def auth_tenant_me(user: User = Depends(get_current_user), session: Session = Depends(get_db_session)):
    tenant = session.scalar(select(Tenant).where(Tenant.id == user.tenant_id))
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return {
        "id": tenant.id,
        "name": tenant.name,
        "slug": tenant.slug,
        "status": tenant.status,
        "created_at": tenant.created_at,
    }

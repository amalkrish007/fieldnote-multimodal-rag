from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password, verify_password
from app.auth.schemas import AdminCreateUserRequest, LoginRequest, RegisterRequest
from app.auth.tokens import create_access_token
from app.db.models import Tenant, User

ALLOWED_ROLES = {"admin", "manager", "technician"}
PUBLIC_REGISTER_ROLE = "technician"


class AuthError(Exception):
    def __init__(self, message: str, *, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def get_active_tenant_by_slug(session: Session, slug: str) -> Tenant:
    tenant = session.scalar(select(Tenant).where(Tenant.slug == slug))
    if tenant is None or tenant.status != "active":
        raise AuthError("Invalid credentials", status_code=401)
    return tenant


def register_public_user(session: Session, payload: RegisterRequest) -> User:
    tenant = session.scalar(select(Tenant).where(Tenant.slug == payload.tenant_slug))
    if tenant is None or tenant.status != "active":
        raise AuthError("Tenant not found or inactive", status_code=400)

    user = User(
        tenant_id=tenant.id,
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
        role=PUBLIC_REGISTER_ROLE,
        classification_clearance=0,
        is_active=True,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise AuthError("Email already registered for this tenant", status_code=409) from exc
    return user


def admin_create_user(session: Session, admin: User, payload: AdminCreateUserRequest) -> User:
    if admin.role != "admin":
        raise AuthError("Administrator role required", status_code=403)
    if payload.role not in ALLOWED_ROLES:
        raise AuthError("Invalid role", status_code=422)

    user = User(
        tenant_id=admin.tenant_id,  # force admin's tenant; never trust client tenant_id
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        classification_clearance=payload.classification_clearance,
        is_active=payload.is_active,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise AuthError("Email already registered for this tenant", status_code=409) from exc
    return user


def authenticate_user(session: Session, payload: LoginRequest) -> tuple[User, str, object]:
    # Generic failures avoid account enumeration across tenants/emails.
    invalid = AuthError("Invalid credentials", status_code=401)

    tenant = session.scalar(select(Tenant).where(Tenant.slug == payload.tenant_slug))
    if tenant is None or tenant.status != "active":
        raise invalid

    user = session.scalar(
        select(User).where(
            User.tenant_id == tenant.id,
            User.email == str(payload.email).lower(),
        )
    )
    if user is None or not user.is_active:
        raise invalid
    if not verify_password(payload.password, user.password_hash):
        raise invalid

    token, expires_at = create_access_token(user_id=user.id, tenant_id=user.tenant_id)
    return user, token, expires_at


def load_user_for_token(session: Session, *, user_id: str, tenant_id: str) -> User:
    user = session.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise AuthError("Could not validate credentials", status_code=401)
    if user.tenant_id != tenant_id:
        raise AuthError("Could not validate credentials", status_code=401)

    tenant = session.scalar(select(Tenant).where(Tenant.id == user.tenant_id))
    if tenant is None or tenant.status != "active":
        raise AuthError("Could not validate credentials", status_code=401)
    return user

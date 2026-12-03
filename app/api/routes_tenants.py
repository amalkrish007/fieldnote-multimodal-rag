from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.db.models import Tenant, User
from app.db.session import get_db_session

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.get("/me")
def get_my_tenant(user: User = Depends(get_current_user), session: Session = Depends(get_db_session)):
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

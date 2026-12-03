from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth.passwords import hash_password
from app.db.models import Tenant, User


@pytest.fixture()
def auth_client(db_engine, monkeypatch: pytest.MonkeyPatch):
    """HTTP client with per-request DB sessions against the isolated test engine."""
    from app.config import settings
    from app.db.session import get_db_session, get_session_factory
    from app.main import app

    monkeypatch.setattr(settings, "app_env", "test")
    monkeypatch.setattr(settings, "allow_insecure_jwt", True)
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "jwt_algorithm", "HS256")
    monkeypatch.setattr(settings, "access_token_expire_minutes", 60)

    def _override_db():
        session = get_session_factory()()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_db_session] = _override_db
    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def seeded_tenant_admin(db_session):
    tenant = Tenant(name="Auth Co", slug="auth-co", status="active")
    db_session.add(tenant)
    db_session.flush()
    admin = User(
        tenant_id=tenant.id,
        email="admin@auth.example.com",
        password_hash=hash_password("AdminPass123!"),
        role="admin",
        classification_clearance=3,
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(tenant)
    db_session.refresh(admin)
    return tenant, admin

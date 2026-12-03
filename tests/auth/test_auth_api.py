from __future__ import annotations

import pytest

from app.auth.passwords import hash_password
from app.auth.tokens import create_access_token
from app.config import settings
from app.db.models import User
from app.db.session import get_session_factory


def test_register_and_login_and_me(auth_client, seeded_tenant_admin):
    client = auth_client
    tenant, _admin = seeded_tenant_admin

    response = client.post(
        "/auth/register",
        json={
            "tenant_slug": tenant.slug,
            "email": "tech@auth.example.com",
            "password": "TechPass123!",
        },
    )
    assert response.status_code == 201
    body = response.json()["user"]
    assert body["role"] == "technician"
    assert body["classification_clearance"] == 0
    assert "password_hash" not in body

    login = client.post(
        "/auth/login",
        json={
            "tenant_slug": tenant.slug,
            "email": "tech@auth.example.com",
            "password": "TechPass123!",
        },
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "tech@auth.example.com"
    assert me.json()["tenant_id"] == tenant.id

    tenant_me = client.get("/tenants/me", headers={"Authorization": f"Bearer {token}"})
    assert tenant_me.status_code == 200
    assert tenant_me.json()["slug"] == tenant.slug


def test_register_rejects_duplicate_email(auth_client, seeded_tenant_admin):
    client = auth_client
    tenant, _admin = seeded_tenant_admin
    payload = {
        "tenant_slug": tenant.slug,
        "email": "dup@auth.example.com",
        "password": "TechPass123!",
    }
    assert client.post("/auth/register", json=payload).status_code == 201
    assert client.post("/auth/register", json=payload).status_code == 409


def test_register_rejects_invalid_tenant(auth_client, db_engine):
    client = auth_client
    response = client.post(
        "/auth/register",
        json={
            "tenant_slug": "missing-tenant",
            "email": "x@auth.example.com",
            "password": "TechPass123!",
        },
    )
    assert response.status_code == 400


def test_public_register_cannot_create_admin(auth_client, seeded_tenant_admin):
    client = auth_client
    tenant, _admin = seeded_tenant_admin
    response = client.post(
        "/auth/register",
        json={
            "tenant_slug": tenant.slug,
            "email": "sneaky@auth.example.com",
            "password": "TechPass123!",
            "role": "admin",
            "classification_clearance": 9,
        },
    )
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "technician"
    assert response.json()["user"]["classification_clearance"] == 0


def test_login_failures(auth_client, seeded_tenant_admin):
    client = auth_client
    tenant, admin = seeded_tenant_admin

    assert (
        client.post(
            "/auth/login",
            json={"tenant_slug": tenant.slug, "email": admin.email, "password": "wrong"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/auth/login",
            json={"tenant_slug": tenant.slug, "email": "nope@auth.example.com", "password": "x"},
        ).status_code
        == 401
    )

    session = get_session_factory()()
    try:
        db_admin = session.get(User, admin.id)
        db_admin.is_active = False
        session.commit()
    finally:
        session.close()

    assert (
        client.post(
            "/auth/login",
            json={"tenant_slug": tenant.slug, "email": admin.email, "password": "AdminPass123!"},
        ).status_code
        == 401
    )

    session = get_session_factory()()
    try:
        from app.db.models import Tenant

        db_admin = session.get(User, admin.id)
        db_admin.is_active = True
        db_tenant = session.get(Tenant, tenant.id)
        db_tenant.status = "suspended"
        session.commit()
    finally:
        session.close()

    assert (
        client.post(
            "/auth/login",
            json={"tenant_slug": tenant.slug, "email": admin.email, "password": "AdminPass123!"},
        ).status_code
        == 401
    )


def test_me_requires_bearer(auth_client, seeded_tenant_admin):
    client = auth_client
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_inactive_user_token_rejected(auth_client, seeded_tenant_admin, monkeypatch):
    client = auth_client
    tenant, admin = seeded_tenant_admin
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")

    token, _ = create_access_token(user_id=admin.id, tenant_id=tenant.id)
    session = get_session_factory()()
    try:
        db_admin = session.get(User, admin.id)
        db_admin.is_active = False
        session.commit()
    finally:
        session.close()

    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_require_roles_allows_admin_and_blocks_technician(auth_client, seeded_tenant_admin):
    client = auth_client
    tenant, admin = seeded_tenant_admin

    login = client.post(
        "/auth/login",
        json={"tenant_slug": tenant.slug, "email": admin.email, "password": "AdminPass123!"},
    )
    admin_token = login.json()["access_token"]

    created = client.post(
        "/auth/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "email": "manager@auth.example.com",
            "password": "ManagerPass123!",
            "role": "manager",
            "classification_clearance": 2,
        },
    )
    assert created.status_code == 201
    assert created.json()["user"]["role"] == "manager"

    session = get_session_factory()()
    try:
        tech = User(
            tenant_id=tenant.id,
            email="tech2@auth.example.com",
            password_hash=hash_password("TechPass123!"),
            role="technician",
            classification_clearance=0,
        )
        session.add(tech)
        session.commit()
    finally:
        session.close()

    tech_login = client.post(
        "/auth/login",
        json={"tenant_slug": tenant.slug, "email": "tech2@auth.example.com", "password": "TechPass123!"},
    )
    tech_token = tech_login.json()["access_token"]
    denied = client.post(
        "/auth/admin/users",
        headers={"Authorization": f"Bearer {tech_token}"},
        json={
            "email": "x@auth.example.com",
            "password": "TechPass123!",
            "role": "technician",
        },
    )
    assert denied.status_code == 403


def test_role_change_in_db_is_honored_after_token_issued(auth_client, seeded_tenant_admin, monkeypatch):
    client = auth_client
    tenant, admin = seeded_tenant_admin
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")

    token, _ = create_access_token(user_id=admin.id, tenant_id=tenant.id)
    session = get_session_factory()()
    try:
        db_admin = session.get(User, admin.id)
        db_admin.role = "technician"
        session.commit()
    finally:
        session.close()

    denied = client.post(
        "/auth/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "new@auth.example.com",
            "password": "TechPass123!",
            "role": "technician",
        },
    )
    assert denied.status_code == 403


def test_jwt_secret_required_outside_test(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "allow_insecure_jwt", False)
    monkeypatch.setattr(settings, "jwt_secret", "short")
    with pytest.raises(RuntimeError):
        settings.require_jwt_secret()

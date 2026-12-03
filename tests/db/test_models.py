from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.models import AuditLog, Document, Tenant, User


def test_tenant_user_document_relationships(db_session):
    tenant = Tenant(name="Acme HVAC", slug="acme-hvac", status="active")
    db_session.add(tenant)
    db_session.flush()

    user = User(
        tenant_id=tenant.id,
        email="admin@acme.test",
        password_hash="hashed-not-real",
        role="admin",
        classification_clearance=3,
        is_active=True,
    )
    document = Document(
        tenant_id=tenant.id,
        document_id="doc:manual-1",
        document_name="manual.pdf",
        document_version="v1",
        classification_level=2,
        allowed_roles=["admin", "manager"],
        allowed_users=[],
        ingestion_status="pending",
    )
    db_session.add_all([user, document])
    db_session.flush()

    audit = AuditLog(
        tenant_id=tenant.id,
        user_id=user.id,
        action="document.create",
        resource_type="document",
        resource_id=document.document_id,
        details={"document_name": document.document_name},
    )
    db_session.add(audit)
    db_session.commit()

    db_session.refresh(tenant)
    assert len(tenant.users) == 1
    assert len(tenant.documents) == 1
    assert len(tenant.audit_logs) == 1
    assert tenant.users[0].email == "admin@acme.test"
    assert tenant.users[0].classification_clearance == 3
    assert tenant.users[0].role == "admin"
    assert tenant.documents[0].allowed_roles == ["admin", "manager"]


def test_email_unique_within_tenant_only(db_session):
    tenant_a = Tenant(name="Tenant A", slug="tenant-a")
    tenant_b = Tenant(name="Tenant B", slug="tenant-b")
    db_session.add_all([tenant_a, tenant_b])
    db_session.flush()

    db_session.add(
        User(
            tenant_id=tenant_a.id,
            email="shared@example.com",
            password_hash="hash-a",
            role="technician",
            classification_clearance=1,
        )
    )
    db_session.flush()

    # Same email in another tenant is allowed.
    db_session.add(
        User(
            tenant_id=tenant_b.id,
            email="shared@example.com",
            password_hash="hash-b",
            role="manager",
            classification_clearance=2,
        )
    )
    db_session.flush()

    # Same email in same tenant is rejected.
    db_session.add(
        User(
            tenant_id=tenant_a.id,
            email="shared@example.com",
            password_hash="hash-a2",
            role="admin",
            classification_clearance=3,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_classification_clearance_independent_of_role(db_session):
    tenant = Tenant(name="Clearance Co", slug="clearance-co")
    db_session.add(tenant)
    db_session.flush()

    tech_high = User(
        tenant_id=tenant.id,
        email="tech@clearance.test",
        password_hash="hash",
        role="technician",
        classification_clearance=3,
    )
    admin_low = User(
        tenant_id=tenant.id,
        email="admin@clearance.test",
        password_hash="hash",
        role="admin",
        classification_clearance=0,
    )
    db_session.add_all([tech_high, admin_low])
    db_session.commit()

    assert tech_high.role == "technician" and tech_high.classification_clearance == 3
    assert admin_low.role == "admin" and admin_low.classification_clearance == 0


def test_admin_is_tenant_scoped_by_foreign_key(db_session):
    tenant_a = Tenant(name="A", slug="a-co")
    tenant_b = Tenant(name="B", slug="b-co")
    db_session.add_all([tenant_a, tenant_b])
    db_session.flush()

    admin_a = User(
        tenant_id=tenant_a.id,
        email="admin@a.test",
        password_hash="hash",
        role="admin",
        classification_clearance=3,
    )
    db_session.add(admin_a)
    db_session.commit()

    assert admin_a.tenant_id == tenant_a.id
    assert admin_a.tenant_id != tenant_b.id

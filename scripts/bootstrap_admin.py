from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bootstrap the first Fieldnote tenant and administrator (tenant-scoped)."
    )
    parser.add_argument("--tenant-name", default=os.getenv("BOOTSTRAP_TENANT_NAME"))
    parser.add_argument("--tenant-slug", default=os.getenv("BOOTSTRAP_TENANT_SLUG"))
    parser.add_argument("--admin-email", default=os.getenv("BOOTSTRAP_ADMIN_EMAIL"))
    parser.add_argument(
        "--classification-clearance",
        type=int,
        default=int(os.getenv("BOOTSTRAP_ADMIN_CLEARANCE", "3")),
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow creating an additional tenant even if tenants already exist.",
    )
    args = parser.parse_args()

    tenant_name = args.tenant_name or input("Tenant name: ").strip()
    tenant_slug = args.tenant_slug or input("Tenant slug: ").strip()
    admin_email = (args.admin_email or input("Admin email: ").strip()).lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Admin password (input hidden): ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            print("Passwords do not match.", file=sys.stderr)
            sys.exit(1)

    if not tenant_name or not tenant_slug or not admin_email or not password:
        print("Tenant name/slug, admin email, and password are required.", file=sys.stderr)
        sys.exit(1)
    if len(password) < 8:
        print("Admin password must be at least 8 characters.", file=sys.stderr)
        sys.exit(1)

    from sqlalchemy import func, select

    from app.auth.passwords import hash_password
    from app.db.models import Tenant, User
    from app.db.session import get_session_factory, init_db

    init_db()
    session = get_session_factory()()
    try:
        existing_tenants = session.scalar(select(func.count()).select_from(Tenant)) or 0
        if existing_tenants > 0 and not args.force:
            print(
                "Tenants already exist. Refusing to bootstrap without --force "
                "to avoid accidental duplicate setup.",
                file=sys.stderr,
            )
            sys.exit(2)

        existing_slug = session.scalar(select(Tenant).where(Tenant.slug == tenant_slug))
        if existing_slug is not None:
            print(f"Tenant slug already exists: {tenant_slug}", file=sys.stderr)
            sys.exit(3)

        tenant = Tenant(name=tenant_name, slug=tenant_slug, status="active")
        session.add(tenant)
        session.flush()

        admin = User(
            tenant_id=tenant.id,
            email=admin_email,
            password_hash=hash_password(password),
            role="admin",
            classification_clearance=args.classification_clearance,
            is_active=True,
        )
        session.add(admin)
        session.commit()
        print("Bootstrap complete.")
        print(f"tenant_id={tenant.id}")
        print(f"tenant_slug={tenant.slug}")
        print(f"admin_user_id={admin.id}")
        print(f"admin_email={admin.email}")
        print("Password and JWT secrets were not printed.")
    except Exception as exc:  # pragma: no cover - CLI failure path
        session.rollback()
        print(f"Bootstrap failed: {type(exc).__name__}", file=sys.stderr)
        sys.exit(1)
    finally:
        session.close()


if __name__ == "__main__":
    main()

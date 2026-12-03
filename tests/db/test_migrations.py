from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

ROOT = Path(__file__).resolve().parents[2]


def test_alembic_upgrade_and_downgrade_on_sqlite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "alembic_test.db"
    url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)

    from app.config import settings

    settings.database_url = url

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))

    command.upgrade(cfg, "head")
    engine = create_engine(url)
    tables = set(inspect(engine).get_table_names())
    assert {"tenants", "users", "documents", "audit_logs", "alembic_version"}.issubset(tables)

    user_cols = {c["name"] for c in inspect(engine).get_columns("users")}
    assert "classification_clearance" in user_cols
    assert "tenant_id" in user_cols

    command.downgrade(cfg, "base")
    tables_after = set(inspect(engine).get_table_names())
    assert "tenants" not in tables_after
    assert "users" not in tables_after
    assert "documents" not in tables_after
    assert "audit_logs" not in tables_after
    engine.dispose()

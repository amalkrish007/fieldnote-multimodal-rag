from __future__ import annotations

from app.db.session import _normalize_database_url


def test_normalize_postgres_urls():
    assert _normalize_database_url("postgresql://u:p@localhost/db").startswith("postgresql+psycopg://")
    assert _normalize_database_url("postgres://u:p@localhost/db").startswith("postgresql+psycopg://")
    assert _normalize_database_url("sqlite:///./data/fieldnote.db") == "sqlite:///./data/fieldnote.db"


def test_settings_exposes_database_url():
    from app.config import Settings

    cfg = Settings(database_url="sqlite:///./tmp.db")
    assert cfg.database_url.startswith("sqlite:///")

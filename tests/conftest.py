from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

# Configure environment before app imports resolve settings singletons in workers.
os.environ["APP_ENV"] = "test"
os.environ["QDRANT_MODE"] = "memory"
os.environ["MIN_RETRIEVAL_SCORE"] = "0.0"
os.environ["FIELDNOTE_DISABLE_MODEL_LOAD"] = "1"
os.environ["TOP_K"] = "5"
os.environ["CHUNK_SIZE_TOKENS"] = "50"
os.environ["CHUNK_OVERLAP_TOKENS"] = "10"
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "unit-test-secret-key-32chars-minimum")
os.environ.setdefault("ALLOW_INSECURE_JWT", "true")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")


@pytest.fixture()
def tmp_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    upload = tmp_path / "uploads"
    registry = tmp_path / "documents.json"
    upload.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("UPLOAD_DIR", str(upload))
    monkeypatch.setenv("DOCUMENTS_REGISTRY_PATH", str(registry))

    from app.config import settings

    settings.upload_dir = str(upload)
    settings.documents_registry_path = str(registry)
    settings.app_env = "test"
    settings.qdrant_mode = "memory"
    settings.min_retrieval_score = 0.0

    from app.api import deps
    from app.embeddings import text_encoder as te
    from app.storage import factory as store_factory

    store_factory.reset_vector_store()
    deps.get_document_service.cache_clear()
    deps.get_query_service.cache_clear()
    te._INSTANCE = te.TextEncoder(allow_model_load=False)

    yield {"upload": upload, "registry": registry}

    store_factory.reset_vector_store()
    deps.get_document_service.cache_clear()
    deps.get_query_service.cache_clear()


@pytest.fixture()
def db_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolated on-disk SQLite engine for each test (supports multi-connection + FKs)."""
    db_path = tmp_path / "fieldnote_test.db"
    url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)

    from app.config import settings
    from app.db.session import init_db, reset_engine

    settings.database_url = url
    reset_engine()
    engine = init_db(url=url)
    try:
        yield engine
    finally:
        engine.dispose()
        reset_engine()
        if db_path.exists():
            db_path.unlink(missing_ok=True)


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    from app.db.session import get_session_factory

    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

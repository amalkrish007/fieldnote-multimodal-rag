from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    return url


def get_database_url() -> str:
    return _normalize_database_url(settings.database_url)


def get_engine(*, url: str | None = None, force_new: bool = False) -> Engine:
    global _engine, _session_factory
    if _engine is not None and not force_new and url is None:
        return _engine

    db_url = _normalize_database_url(url or settings.database_url)
    connect_args: dict = {}
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(db_url, future=True, pool_pre_ping=True, connect_args=connect_args)

    if db_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_fk(dbapi_connection, connection_record):  # pragma: no cover
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    if url is None or force_new:
        _engine = engine
        _session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
        logger.info("Database engine initialized for %s", db_url.split("://", 1)[0])
    return engine


def get_session_factory(*, url: str | None = None) -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None or url is not None:
        get_engine(url=url, force_new=url is not None)
    assert _session_factory is not None
    return _session_factory


def get_db_session() -> Generator[Session, None, None]:
    """FastAPI session dependency.

    Callers must commit explicitly on successful writes. Read-only paths need
    no commit. Exceptions trigger rollback.
    """
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(*, url: str | None = None) -> Engine:
    """Create tables from metadata (SQLite tests / local bootstrap).

    Prefer Alembic migrations for PostgreSQL environments.
    """
    from app.db.base import Base
    import app.db.models  # noqa: F401

    engine = get_engine(url=url, force_new=True if url is not None else (_engine is None))
    Base.metadata.create_all(bind=engine)
    return engine


def reset_engine() -> None:
    """Dispose and clear the process-wide engine (tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None

from __future__ import annotations

import threading

from app.config import settings
from app.core.logging import get_logger
from app.storage.memory import InMemoryVectorStore

logger = get_logger(__name__)

_STORE = None
_LOCK = threading.Lock()


def create_vector_store(mode: str | None = None, *, force_new: bool = False):
    """Create or reuse the configured vector store singleton."""
    global _STORE
    if _STORE is not None and not force_new:
        return _STORE

    with _LOCK:
        if _STORE is not None and not force_new:
            return _STORE

        selected = (mode or settings.qdrant_mode).lower()
        if selected == "memory":
            # Prefer pure in-process store for deterministic local/test use.
            # Qdrant :memory: clients are not shareable across instances.
            store: object
            if settings.app_env.lower() in {"test", "testing"} or selected == "memory":
                logger.info("Using InMemoryVectorStore (mode=%s)", selected)
                store = InMemoryVectorStore()
            else:
                store = InMemoryVectorStore()
            _STORE = store
            return _STORE

        try:
            from app.storage.qdrant_store import QdrantVectorStore

            store = QdrantVectorStore(mode=selected)
            store._client.get_collections()
            _STORE = store
            return _STORE
        except Exception as exc:  # pragma: no cover - environment-specific
            logger.warning(
                "Qdrant unavailable (%s). Falling back to InMemoryVectorStore.",
                exc,
            )
            _STORE = InMemoryVectorStore()
            return _STORE


def reset_vector_store() -> None:
    """Reset singleton (tests only)."""
    global _STORE
    with _LOCK:
        _STORE = None

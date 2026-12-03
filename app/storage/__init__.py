"""Storage adapters for vectors and document metadata."""

from .document_registry import DocumentRegistry
from .factory import create_vector_store
from .base import VectorStore

__all__ = ["DocumentRegistry", "VectorStore", "create_vector_store"]

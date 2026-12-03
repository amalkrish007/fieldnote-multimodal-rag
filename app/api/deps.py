from __future__ import annotations

from functools import lru_cache

from app.services.document_service import DocumentService
from app.services.query_service import QueryService


@lru_cache
def get_document_service() -> DocumentService:
    return DocumentService()


@lru_cache
def get_query_service() -> QueryService:
    return QueryService()

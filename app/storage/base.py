from __future__ import annotations

from typing import Any, Protocol


class VectorStore(Protocol):
    def ensure_collection(self, vector_size: int) -> None: ...

    def upsert(self, points: list[dict[str, Any]]) -> int: ...

    def search(
        self,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]: ...

    def delete_by_document_id(self, document_id: str) -> int: ...

    def count(self) -> int: ...

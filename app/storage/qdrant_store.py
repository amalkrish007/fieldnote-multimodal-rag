from __future__ import annotations

from typing import Any

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class QdrantVectorStore:
    """Qdrant-backed vector store (local path, remote server, or memory)."""

    def __init__(
        self,
        *,
        mode: str | None = None,
        collection: str | None = None,
    ):
        from qdrant_client import QdrantClient

        self.mode = (mode or settings.qdrant_mode).lower()
        self.collection = collection or settings.qdrant_collection
        self._client = self._build_client(QdrantClient)
        self._vector_size: int | None = None

    def _build_client(self, qdrant_client_cls):
        if self.mode == "memory":
            logger.info("Using in-memory Qdrant client")
            return qdrant_client_cls(location=":memory:")
        if self.mode == "server":
            logger.info("Using Qdrant server at %s", settings.qdrant_url)
            return qdrant_client_cls(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key or None,
            )
        path = str(settings.qdrant_storage_path)
        settings.qdrant_storage_path.mkdir(parents=True, exist_ok=True)
        logger.info("Using local Qdrant path %s", path)
        return qdrant_client_cls(path=path)

    def ensure_collection(self, vector_size: int) -> None:
        from qdrant_client.http import models as qmodels

        self._vector_size = vector_size
        names = {c.name for c in self._client.get_collections().collections}
        if self.collection in names:
            return
        self._client.create_collection(
            collection_name=self.collection,
            vectors_config=qmodels.VectorParams(
                size=vector_size,
                distance=qmodels.Distance.COSINE,
            ),
        )
        logger.info("Created Qdrant collection %s (dim=%s)", self.collection, vector_size)

    def upsert(self, points: list[dict[str, Any]]) -> int:
        from qdrant_client.http import models as qmodels

        if not points:
            return 0
        if self._vector_size is None and points[0].get("vector"):
            self.ensure_collection(len(points[0]["vector"]))

        qdrant_points = []
        for point in points:
            vector = point["vector"]
            if isinstance(vector, list) and vector and isinstance(vector[0], (list, tuple)):
                vector = list(vector[0])
            qdrant_points.append(
                qmodels.PointStruct(
                    id=point["id"],
                    vector=[float(x) for x in vector],
                    payload=point.get("payload") or {},
                )
            )
        self._client.upsert(collection_name=self.collection, points=qdrant_points)
        return len(qdrant_points)

    def search(
        self,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        from qdrant_client.http import models as qmodels

        query_filter = None
        if filters:
            query_filter = qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key=key,
                        match=qmodels.MatchValue(value=value),
                    )
                    for key, value in filters.items()
                ]
            )

        vector = query_vector
        if isinstance(vector, list) and vector and isinstance(vector[0], (list, tuple)):
            vector = list(vector[0])

        hits = self._client.search(
            collection_name=self.collection,
            query_vector=[float(x) for x in vector],
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        )
        results: list[dict[str, Any]] = []
        for hit in hits:
            payload = dict(hit.payload or {})
            payload["score"] = float(hit.score)
            payload["id"] = str(hit.id)
            results.append(payload)
        return results

    def delete_by_document_id(self, document_id: str) -> int:
        from qdrant_client.http import models as qmodels

        self._client.delete(
            collection_name=self.collection,
            points_selector=qmodels.FilterSelector(
                filter=qmodels.Filter(
                    must=[
                        qmodels.FieldCondition(
                            key="document_id",
                            match=qmodels.MatchValue(value=document_id),
                        )
                    ]
                )
            ),
        )
        return 0

    def count(self) -> int:
        info = self._client.get_collection(self.collection)
        return int(info.points_count or 0)

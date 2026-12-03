from __future__ import annotations

import math
from typing import Any


def _flatten_vector(vector: Any) -> list[float]:
    if vector is None:
        return []
    if isinstance(vector, (list, tuple)):
        if not vector:
            return []
        if isinstance(vector[0], (list, tuple)):
            return [float(x) for x in vector[0]]
        return [float(x) for x in vector]
    return []


def cosine_similarity(a: list[float], b: list[float]) -> float:
    a_v = _flatten_vector(a)
    b_v = _flatten_vector(b)
    if not a_v or not b_v:
        return 0.0
    length = min(len(a_v), len(b_v))
    a_v = a_v[:length]
    b_v = b_v[:length]
    if any(isinstance(x, (list, tuple)) for x in a_v + b_v):
        return 0.0
    dot = sum(float(x) * float(y) for x, y in zip(a_v, b_v))
    norm_a = math.sqrt(sum(float(x) * float(x) for x in a_v))
    norm_b = math.sqrt(sum(float(y) * float(y) for y in b_v))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class InMemoryVectorStore:
    """Process-local vector store used for tests and offline smoke runs."""

    def __init__(self):
        self._points: dict[str, dict[str, Any]] = {}
        self._vector_size: int | None = None

    def ensure_collection(self, vector_size: int) -> None:
        self._vector_size = vector_size

    def upsert(self, points: list[dict[str, Any]]) -> int:
        for point in points:
            point_id = str(point["id"])
            vector = _flatten_vector(point.get("vector"))
            payload = dict(point.get("payload") or {})
            self._points[point_id] = {
                "id": point_id,
                "vector": vector,
                "payload": payload,
            }
        return len(points)

    def search(
        self,
        query_vector: list[float],
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        query = _flatten_vector(query_vector)
        results: list[dict[str, Any]] = []
        for point in self._points.values():
            payload = point.get("payload") or {}
            if filters:
                matched = True
                for key, value in filters.items():
                    if payload.get(key) != value:
                        matched = False
                        break
                if not matched:
                    continue
            score = cosine_similarity(query, point.get("vector") or [])
            item = dict(payload)
            item["score"] = score
            item["id"] = point["id"]
            results.append(item)
        results.sort(key=lambda x: x.get("score", 0.0), reverse=True)
        return results[:top_k]

    def delete_by_document_id(self, document_id: str) -> int:
        to_delete = [
            point_id
            for point_id, point in self._points.items()
            if (point.get("payload") or {}).get("document_id") == document_id
        ]
        for point_id in to_delete:
            del self._points[point_id]
        return len(to_delete)

    def count(self) -> int:
        return len(self._points)

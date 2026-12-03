from __future__ import annotations

import threading
from collections import defaultdict
from typing import Any

from app.embeddings.image_encoder import ImageEncoder
from app.embeddings.text_encoder import get_text_encoder
from app.storage.memory import _flatten_vector, cosine_similarity


class InMemoryVectorStore:
    def __init__(self):
        self._collections: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def upsert(self, collection: str, item: dict[str, Any]) -> None:
        stored = dict(item)
        stored["embedding"] = _flatten_vector(stored.get("embedding"))
        self._collections[collection].append(stored)

    def search(self, collection: str, query_vector: list[float], top_k: int = 20, filter_fn=None) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        query = _flatten_vector(query_vector)
        for item in self._collections.get(collection, []):
            if filter_fn and not filter_fn(item):
                continue
            score = cosine_similarity(query, item.get("embedding", []))
            if score > -1.0:
                result = dict(item)
                result["score"] = score
                results.append(result)
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    @staticmethod
    def _cosine_similarity(a: list[float], b: list[float]) -> float:
        return cosine_similarity(a, b)


class RetrievalService:
    """Legacy multimodal retrieval used by /ingest."""

    def __init__(self, vector_store: InMemoryVectorStore | None = None):
        self.vector_store = vector_store or InMemoryVectorStore()
        self.text_encoder = get_text_encoder()
        self._image_encoder: ImageEncoder | None = None
        self.sources: dict[str, dict[str, Any]] = {}

    @property
    def image_encoder(self) -> ImageEncoder:
        if self._image_encoder is None:
            self._image_encoder = ImageEncoder()
        return self._image_encoder

    def ingest_chunk(self, collection: str, chunk: dict[str, Any]) -> None:
        item = dict(chunk)
        content = str(item.get("content", ""))
        if item.get("modality") == "image":
            item["embedding"] = _flatten_vector(
                self.image_encoder.encode(item.get("metadata", {}).get("image_path") or content)
            )
        else:
            item["embedding"] = self.text_encoder.encode_one(content)
        self.vector_store.upsert(collection, item)
        self.sources[item["source_id"]] = {
            "source_id": item["source_id"],
            "title": item.get("metadata", {}).get("filename") or item["source_id"],
            "source_type": item["source_type"],
            "path": item.get("metadata", {}).get("source_path"),
            "page_number": item.get("metadata", {}).get("page_number"),
            "timestamp_start": item.get("metadata", {}).get("timestamp_start"),
            "timestamp_end": item.get("metadata", {}).get("timestamp_end"),
            "equipment_model": item.get("metadata", {}).get("equipment_model"),
            "url": item.get("metadata", {}).get("image_path") or item.get("metadata", {}).get("source_path"),
        }

    def search_text(self, query: str, top_k: int = 20, equipment_model: str | None = None):
        query_vector = self.text_encoder.encode_one(query)
        filter_fn = lambda item: not equipment_model or item.get("metadata", {}).get("equipment_model") in (None, equipment_model)
        return self.vector_store.search("manual_text", query_vector, top_k=top_k, filter_fn=filter_fn)

    def search_image(self, query: str, top_k: int = 20, equipment_model: str | None = None):
        # Text-to-image uses hash/path fallback until a proper text tower is wired.
        query_vector = _flatten_vector(self.image_encoder.encode(query))
        filter_fn = lambda item: not equipment_model or item.get("metadata", {}).get("equipment_model") in (None, equipment_model)
        return self.vector_store.search("image_index", query_vector, top_k=top_k, filter_fn=filter_fn)

    def search_audio(self, query: str, top_k: int = 20, equipment_model: str | None = None):
        query_vector = self.text_encoder.encode_one(query)
        filter_fn = lambda item: not equipment_model or item.get("metadata", {}).get("equipment_model") in (None, equipment_model)
        return self.vector_store.search("audio_text", query_vector, top_k=top_k, filter_fn=filter_fn)

    def search_all(self, query: str, top_k: int = 20, equipment_model: str | None = None):
        results: dict[str, list] = {"text": [], "image": [], "audio": []}
        errors: dict[str, str] = {}

        def _run(name: str, fn):
            try:
                results[name] = fn()
            except Exception as exc:  # pragma: no cover
                errors[name] = str(exc)
                results[name] = []

        threads = [
            threading.Thread(target=_run, args=("text", lambda: self.search_text(query, top_k, equipment_model))),
            threading.Thread(target=_run, args=("image", lambda: self.search_image(query, top_k, equipment_model))),
            threading.Thread(target=_run, args=("audio", lambda: self.search_audio(query, top_k, equipment_model))),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if errors:
            results["_errors"] = errors  # type: ignore[assignment]
        return results

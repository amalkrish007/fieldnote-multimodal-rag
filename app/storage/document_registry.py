from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.schemas import DocumentRecord


class DocumentRegistry:
    """Lightweight JSON-backed document catalog for Phase 1."""

    def __init__(self, path: Path | None = None):
        self.path = path or settings.registry_path
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({"documents": {}})

    def _read(self) -> dict[str, Any]:
        with self.path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _write(self, data: dict[str, Any]) -> None:
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, default=str)
        tmp.replace(self.path)

    def upsert(self, record: DocumentRecord) -> DocumentRecord:
        with self._lock:
            data = self._read()
            documents = data.setdefault("documents", {})
            documents[record.document_id] = record.model_dump(mode="json")
            self._write(data)
        return record

    def list_documents(self) -> list[DocumentRecord]:
        with self._lock:
            data = self._read()
        docs = [
            DocumentRecord.model_validate(item)
            for item in data.get("documents", {}).values()
        ]
        docs.sort(key=lambda d: d.ingested_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        return docs

    def get(self, document_id: str) -> DocumentRecord | None:
        with self._lock:
            data = self._read()
        raw = data.get("documents", {}).get(document_id)
        return DocumentRecord.model_validate(raw) if raw else None

    def delete(self, document_id: str) -> bool:
        with self._lock:
            data = self._read()
            documents = data.get("documents", {})
            if document_id not in documents:
                return False
            del documents[document_id]
            self._write(data)
        return True

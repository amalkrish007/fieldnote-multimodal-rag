from __future__ import annotations

import hashlib
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.chunking.text_chunker import chunk_text
from app.config import settings
from app.core.logging import get_logger
from app.embeddings.text_encoder import TextEncoder, get_text_encoder
from app.ingestion.document_loader import discover_documents, load_document
from app.schemas import DocumentIngestResponse, DocumentRecord, DocumentUploadResponse
from app.storage.document_registry import DocumentRegistry
from app.storage.factory import create_vector_store

logger = get_logger(__name__)


def _point_id(chunk_id: str) -> str:
    digest = hashlib.md5(chunk_id.encode("utf-8")).hexdigest()
    return str(uuid.UUID(digest))


class DocumentService:
    def __init__(
        self,
        *,
        vector_store=None,
        registry: DocumentRegistry | None = None,
        encoder: TextEncoder | None = None,
    ):
        self.vector_store = vector_store or create_vector_store()
        self.registry = registry or DocumentRegistry()
        self.encoder = encoder or get_text_encoder()
        self.vector_store.ensure_collection(self.encoder.dimension)

    def save_uploads(self, files: list[tuple[str, bytes]]) -> DocumentUploadResponse:
        settings.upload_path.mkdir(parents=True, exist_ok=True)
        saved: list[dict[str, str]] = []
        for filename, content in files:
            safe_name = Path(filename).name
            target = settings.upload_path / safe_name
            if target.exists():
                stem = target.stem
                suffix = target.suffix
                target = settings.upload_path / f"{stem}_{uuid.uuid4().hex[:8]}{suffix}"
            target.write_bytes(content)
            saved.append({"filename": target.name, "path": str(target)})
        return DocumentUploadResponse(status="ok", saved=saved)

    def list_documents(self) -> list[DocumentRecord]:
        return self.registry.list_documents()

    def ingest_paths(self, paths: list[Path]) -> DocumentIngestResponse:
        start = time.perf_counter()
        processed: list[DocumentRecord] = []
        total_chunks = 0

        for path in paths:
            if not path.exists() or not path.is_file():
                logger.warning("Skipping missing file %s", path)
                continue
            try:
                record, chunk_count = self._ingest_file(path)
            except Exception as exc:
                logger.exception("Failed to ingest %s: %s", path, exc)
                continue
            processed.append(record)
            total_chunks += chunk_count

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return DocumentIngestResponse(
            status="ok",
            documents_processed=len(processed),
            chunks_upserted=total_chunks,
            documents=processed,
            latency_ms=elapsed_ms,
        )

    def ingest_from_request(
        self,
        *,
        paths: list[str] | None = None,
        source_root: str | None = None,
    ) -> DocumentIngestResponse:
        file_paths: list[Path] = []
        if paths:
            file_paths.extend(Path(p) for p in paths)
        elif source_root:
            file_paths.extend(discover_documents(source_root))
        else:
            settings.upload_path.mkdir(parents=True, exist_ok=True)
            file_paths.extend(discover_documents(settings.upload_path))
            # Also support classic raw/manuals location for convenience
            manuals = settings.project_root / "data" / "raw" / "manuals"
            file_paths.extend(discover_documents(manuals))

        # De-duplicate while preserving order
        seen: set[str] = set()
        unique: list[Path] = []
        for path in file_paths:
            key = str(path.resolve()) if path.exists() else str(path)
            if key in seen:
                continue
            seen.add(key)
            unique.append(path)
        return self.ingest_paths(unique)

    def _ingest_file(self, path: Path) -> tuple[DocumentRecord, int]:
        document = load_document(path)
        document_id = document["document_id"]
        self.vector_store.delete_by_document_id(document_id)

        points: list[dict[str, Any]] = []
        chunk_counter = 0
        for page in document["pages"]:
            page_number = page["page_number"]
            page_text = page.get("text") or ""
            if not page_text.strip():
                continue
            for piece in chunk_text(page_text):
                chunk_id = f"{document_id}:p{page_number}:c{piece.chunk_index}"
                embedding = self.encoder.encode_one(piece.text)
                payload = {
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "source_id": document_id,
                    "source_type": document["source_type"],
                    "modality": "text",
                    "content": piece.text,
                    "filename": document["filename"],
                    "page_number": page_number,
                    "source_path": document["path"],
                    "chunk_index": piece.chunk_index,
                    "token_estimate": piece.token_estimate,
                    "corpus_version": settings.corpus_version,
                }
                points.append(
                    {
                        "id": _point_id(chunk_id),
                        "vector": embedding,
                        "payload": payload,
                    }
                )
                chunk_counter += 1

        if points:
            self.vector_store.upsert(points)

        # Keep a durable copy under processed for auditability
        processed_dir = settings.project_root / "data" / "processed" / "documents"
        processed_dir.mkdir(parents=True, exist_ok=True)
        archived = processed_dir / Path(document["filename"]).name
        if Path(document["path"]).resolve() != archived.resolve():
            shutil.copy2(document["path"], archived)

        record = DocumentRecord(
            document_id=document_id,
            filename=document["filename"],
            source_type=document["source_type"],
            path=document["path"],
            page_count=document.get("page_count"),
            chunk_count=chunk_counter,
            content_hash=document.get("content_hash"),
            ingested_at=datetime.now(timezone.utc),
            status="ingested",
            metadata={"archived_path": str(archived)},
        )
        self.registry.upsert(record)
        logger.info(
            "Ingested %s (%s chunks)",
            document["filename"],
            chunk_counter,
        )
        return record, chunk_counter

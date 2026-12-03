from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_auth import router as auth_router
from app.api.routes_documents import router as documents_router
from app.api.routes_health import router as health_router
from app.api.routes_query import router as query_router
from app.api.routes_tenants import router as tenants_router
from app.config import settings
from app.core.logging import configure_logging
from app.ingestion.audio_ingest import ingest_audio
from app.ingestion.image_ingest import ingest_images
from app.ingestion.pdf_ingest import ingest_pdfs
from app.retrieval.fusion import deduplicate_candidates, reciprocal_rank_fusion
from app.retrieval.parallel_search import RetrievalService
from app.schemas import CandidateResult, IngestionRequest, QueryResponse, SourceReference

configure_logging(settings.log_level)

app = FastAPI(
    title="Fieldnote",
    version="0.3.0",
    description="Production-style RAG engineering platform (Phase 3 auth in progress)",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(tenants_router)
app.include_router(documents_router)
app.include_router(query_router)

# Legacy multimodal retrieval path (preserved)
_legacy_retrieval = RetrievalService()


@app.post("/ingest")
def legacy_multimodal_ingest(payload: IngestionRequest | None = None):
    """Legacy multimodal ingest for manuals/photos/calls folders."""
    root = Path(payload.source_root) if payload and payload.source_root else settings.project_root / "data" / "raw"
    start = time.perf_counter()
    pdf_chunks = ingest_pdfs(root / "manuals")
    image_chunks = ingest_images(root / "photos")
    audio_chunks = ingest_audio(root / "calls")

    for chunk in pdf_chunks:
        _legacy_retrieval.ingest_chunk("manual_text", chunk)
    for chunk in image_chunks:
        _legacy_retrieval.ingest_chunk("image_index", chunk)
    for chunk in audio_chunks:
        _legacy_retrieval.ingest_chunk("audio_text", chunk)

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return {
        "status": "ok",
        "ingested": {
            "pdf": len(pdf_chunks),
            "images": len(image_chunks),
            "audio": len(audio_chunks),
        },
        "latency_ms": elapsed_ms,
    }


@app.post("/legacy/query", response_model=QueryResponse)
def legacy_multimodal_query(payload: dict):
    """Preserved multimodal fusion query path."""
    question = str(payload.get("question") or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    top_k = int(payload.get("top_k") or settings.top_k)
    equipment_model = payload.get("equipment_model")
    retrieval_started = time.perf_counter()
    results = _legacy_retrieval.search_all(question, top_k=top_k, equipment_model=equipment_model)
    text_candidates = results.get("text", [])
    image_candidates = results.get("image", [])
    audio_candidates = results.get("audio", [])

    merged = reciprocal_rank_fusion([text_candidates, image_candidates, audio_candidates])
    merged = deduplicate_candidates(merged)
    candidate_map = {item["chunk_id"]: item for item in text_candidates + image_candidates + audio_candidates}
    merged_candidates = []
    for item in merged:
        candidate = candidate_map.get(item["chunk_id"])
        if candidate is not None:
            candidate["score"] = float(item["score"])
            merged_candidates.append(candidate)

    merged_candidates = sorted(
        merged_candidates,
        key=lambda item: item.get("score", 0.0),
        reverse=True,
    )[: settings.rerank_top_n]

    from app.generation.answer import generate_answer

    answer_text, uncertainty, meta = generate_answer(question, merged_candidates)
    retrieval_elapsed_ms = int((time.perf_counter() - retrieval_started) * 1000)

    citations = []
    for candidate in merged_candidates[:5]:
        metadata = candidate.get("metadata", {})
        citations.append(
            SourceReference(
                source_id=candidate.get("source_id", "unknown"),
                document_id=metadata.get("document_id"),
                title=metadata.get("filename") or candidate.get("source_id", "unknown"),
                source_type=candidate.get("source_type", "manual"),
                chunk_id=candidate.get("chunk_id"),
                path=metadata.get("source_path") or metadata.get("image_path"),
                page_number=metadata.get("page_number"),
                timestamp_start=metadata.get("timestamp_start"),
                timestamp_end=metadata.get("timestamp_end"),
                equipment_model=metadata.get("equipment_model"),
                url=metadata.get("image_path") or metadata.get("source_path"),
                score=float(candidate.get("score", 0.0)),
            )
        )

    return QueryResponse(
        answer=answer_text,
        uncertainty=uncertainty,
        insufficient_evidence=bool(meta.get("insufficient_evidence")),
        citations=citations,
        candidates=[
            CandidateResult(
                chunk_id=item.get("chunk_id", ""),
                source_id=item.get("source_id", ""),
                source_type=item.get("source_type", "manual"),
                modality=item.get("modality", "text"),
                content=item.get("content", ""),
                score=float(item.get("score", 0.0)),
                rank=index + 1,
                metadata=item.get("metadata", {}),
            )
            for index, item in enumerate(merged_candidates)
        ],
        retrieval_latency_ms=retrieval_elapsed_ms,
        generation_latency_ms=0,
        model_used=meta.get("model_used"),
    )


@app.get("/sources/{source_id}")
def get_source(source_id: str):
    for item in _legacy_retrieval.sources.values():
        if item["source_id"] == source_id:
            return item
    raise HTTPException(status_code=404, detail="Source not found")

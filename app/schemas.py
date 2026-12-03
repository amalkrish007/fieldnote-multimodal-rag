from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class EvidenceChunk(BaseModel):
    chunk_id: str
    source_id: str
    source_type: Literal["manual", "photo", "audio", "document", "other"] = "document"
    modality: Literal["text", "image", "audio"] = "text"
    content: str
    embedding: list[float] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    score: float = 0.0
    rank: int = 0


class IngestionRequest(BaseModel):
    source_root: str | None = Field(default=None, description="Root folder to ingest")


class DocumentIngestRequest(BaseModel):
    paths: list[str] | None = Field(
        default=None,
        description="Optional explicit file paths. Defaults to upload directory.",
    )
    source_root: str | None = Field(
        default=None,
        description="Optional directory of PDF/TXT files to ingest.",
    )


class SourceReference(BaseModel):
    source_id: str
    document_id: str | None = None
    title: str
    source_type: str
    chunk_id: str | None = None
    path: str | None = None
    page_number: int | None = None
    timestamp_start: float | None = None
    timestamp_end: float | None = None
    equipment_model: str | None = None
    url: str | None = None
    score: float | None = None


class QueryRequest(BaseModel):
    question: str
    equipment_model: str | None = None
    top_k: int | None = None
    filters: dict[str, Any] = Field(default_factory=dict)


class CandidateResult(BaseModel):
    chunk_id: str
    source_id: str
    source_type: str
    modality: str
    content: str
    score: float
    rank: int
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryResponse(BaseModel):
    answer: str
    uncertainty: str = "medium"
    insufficient_evidence: bool = False
    citations: list[SourceReference] = Field(default_factory=list)
    candidates: list[CandidateResult] = Field(default_factory=list)
    retrieval_latency_ms: int = 0
    generation_latency_ms: int = 0
    model_used: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None


class DocumentRecord(BaseModel):
    document_id: str
    filename: str
    source_type: str
    path: str
    page_count: int | None = None
    chunk_count: int = 0
    content_hash: str | None = None
    ingested_at: datetime | None = None
    status: str = "ingested"
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentListResponse(BaseModel):
    documents: list[DocumentRecord] = Field(default_factory=list)
    total: int = 0


class DocumentUploadResponse(BaseModel):
    status: str
    saved: list[dict[str, str]] = Field(default_factory=list)


class DocumentIngestResponse(BaseModel):
    status: str
    documents_processed: int
    chunks_upserted: int
    documents: list[DocumentRecord] = Field(default_factory=list)
    latency_ms: int = 0


class EvaluationEntry(BaseModel):
    question: str
    category: str
    answerable: bool
    expected_answer: str | None = None
    relevant_source_ids: list[str] = Field(default_factory=list)
    relevant_pages: list[int] = Field(default_factory=list)
    relevant_timestamps: list[str] = Field(default_factory=list)

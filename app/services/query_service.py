from __future__ import annotations

import time
from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.embeddings.text_encoder import TextEncoder, get_text_encoder
from app.generation.answer import generate_answer
from app.generation.llm import LLMClient
from app.schemas import CandidateResult, QueryRequest, QueryResponse, SourceReference
from app.storage.factory import create_vector_store

logger = get_logger(__name__)


class QueryService:
    def __init__(
        self,
        *,
        vector_store=None,
        encoder: TextEncoder | None = None,
        llm: LLMClient | None = None,
    ):
        self.vector_store = vector_store or create_vector_store()
        self.encoder = encoder or get_text_encoder()
        self.llm = llm or LLMClient()
        self.vector_store.ensure_collection(self.encoder.dimension)

    def query(self, payload: QueryRequest) -> QueryResponse:
        question = payload.question.strip()
        top_k = payload.top_k or settings.top_k

        retrieval_started = time.perf_counter()
        query_vector = self.encoder.encode_one(question)
        hits = self.vector_store.search(query_vector, top_k=top_k, filters=None)
        retrieval_elapsed_ms = int((time.perf_counter() - retrieval_started) * 1000)

        candidates = [self._hit_to_candidate(hit, rank) for rank, hit in enumerate(hits, start=1)]
        evidence = [self._candidate_to_evidence(c) for c in candidates]

        generation_started = time.perf_counter()
        answer, uncertainty, meta = generate_answer(
            question,
            evidence,
            llm=self.llm,
            min_score=settings.min_retrieval_score if evidence else None,
        )
        generation_elapsed_ms = int((time.perf_counter() - generation_started) * 1000)

        insufficient = bool(meta.get("insufficient_evidence"))
        citations: list[SourceReference] = []
        if not insufficient:
            for candidate in candidates[:5]:
                metadata = candidate.metadata
                citations.append(
                    SourceReference(
                        source_id=candidate.source_id,
                        document_id=metadata.get("document_id"),
                        title=metadata.get("filename") or candidate.source_id,
                        source_type=candidate.source_type,
                        chunk_id=candidate.chunk_id,
                        path=metadata.get("source_path"),
                        page_number=metadata.get("page_number"),
                        url=metadata.get("source_path"),
                        score=candidate.score,
                    )
                )

        usage = meta.get("usage") or {}
        return QueryResponse(
            answer=answer,
            uncertainty=uncertainty,
            insufficient_evidence=insufficient,
            citations=citations,
            # Always retain retrieved candidates for evaluation/debugging.
            candidates=candidates,
            retrieval_latency_ms=retrieval_elapsed_ms,
            generation_latency_ms=generation_elapsed_ms,
            model_used=meta.get("model_used"),
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            total_tokens=usage.get("total_tokens"),
            estimated_cost_usd=meta.get("estimated_cost_usd"),
        )

    @staticmethod
    def _hit_to_candidate(hit: dict[str, Any], rank: int) -> CandidateResult:
        return CandidateResult(
            chunk_id=str(hit.get("chunk_id") or hit.get("id") or ""),
            source_id=str(hit.get("source_id") or hit.get("document_id") or ""),
            source_type=str(hit.get("source_type") or "document"),
            modality=str(hit.get("modality") or "text"),
            content=str(hit.get("content") or ""),
            score=float(hit.get("score") or 0.0),
            rank=rank,
            metadata={
                "document_id": hit.get("document_id"),
                "filename": hit.get("filename"),
                "page_number": hit.get("page_number"),
                "source_path": hit.get("source_path"),
                "chunk_index": hit.get("chunk_index"),
                "corpus_version": hit.get("corpus_version"),
            },
        )

    @staticmethod
    def _candidate_to_evidence(candidate: CandidateResult) -> dict[str, Any]:
        return {
            "chunk_id": candidate.chunk_id,
            "source_id": candidate.source_id,
            "source_type": candidate.source_type,
            "modality": candidate.modality,
            "content": candidate.content,
            "score": candidate.score,
            "metadata": candidate.metadata,
        }

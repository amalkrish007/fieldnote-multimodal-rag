from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.evaluation.dataset import EvaluationQuestion, load_evaluation_dataset
from app.evaluation.judge import LLMJudge
from app.evaluation.metrics import (
    aggregate_mean,
    answer_correctness,
    citation_accuracy,
    faithfulness,
    hit_rate,
    insufficient_evidence_accuracy,
    mean_reciprocal_rank,
    percentile,
    precision_at_k,
    recall_at_k,
    relevance_flags,
)
from app.evaluation.reporter import make_run_directory, write_evaluation_outputs
from app.schemas import QueryRequest
from app.services.document_service import DocumentService
from app.services.query_service import QueryService

logger = get_logger(__name__)


class EvaluationRunner:
    def __init__(
        self,
        *,
        query_service: QueryService | None = None,
        document_service: DocumentService | None = None,
        judge: LLMJudge | None = None,
        use_llm_judge: bool = False,
    ):
        self.query_service = query_service or QueryService()
        self.document_service = document_service
        self.judge = judge or LLMJudge(llm=getattr(self.query_service, "llm", None))
        self.use_llm_judge = use_llm_judge and self.judge.enabled

    def _get_document_service(self) -> DocumentService:
        if self.document_service is None:
            self.document_service = DocumentService(
                vector_store=self.query_service.vector_store,
                encoder=self.query_service.encoder,
            )
        return self.document_service

    def ensure_corpus(self, source_root: str | Path | None = None) -> dict[str, Any]:
        root = Path(source_root) if source_root else settings.project_root / "data" / "raw" / "manuals"
        result = self._get_document_service().ingest_from_request(source_root=str(root))
        return result.model_dump(mode="json")

    def run(
        self,
        dataset_path: str | Path,
        *,
        output_base: str | Path | None = None,
        top_k: int | None = None,
        question_ids: list[str] | None = None,
        categories: list[str] | None = None,
        difficulties: list[str] | None = None,
        label: str | None = None,
        save_as_baseline: bool = False,
        ingest_before_run: bool = False,
        source_root: str | Path | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        questions = load_evaluation_dataset(
            dataset_path,
            question_ids=question_ids,
            categories=categories,
            difficulties=difficulties,
        )
        if not questions:
            raise ValueError("No evaluation questions matched the requested filters")

        ingest_meta = None
        if ingest_before_run:
            ingest_meta = self.ensure_corpus(source_root)

        k = top_k or settings.top_k
        rows: list[dict[str, Any]] = []
        for question in questions:
            rows.append(self._evaluate_one(question, top_k=k))

        total_ms = int((time.perf_counter() - started) * 1000)
        summary = self._summarize(rows, total_ms=total_ms)
        config = self._build_config(
            dataset_path=Path(dataset_path),
            top_k=k,
            question_count=len(questions),
            use_llm_judge=self.use_llm_judge,
            ingest_meta=ingest_meta,
        )

        base = Path(output_base) if output_base else settings.project_root / "data" / "evaluation" / "results"
        run_dir = make_run_directory(base, label=label)
        paths = write_evaluation_outputs(output_dir=run_dir, rows=rows, summary=summary, config=config)

        if save_as_baseline:
            baseline_dir = settings.project_root / "data" / "evaluation" / "baseline"
            baseline_dir.mkdir(parents=True, exist_ok=True)
            # Copy artifacts without deleting prior dated runs under results/
            for key, path in paths.items():
                target = baseline_dir / path.name
                target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
            pointer = {
                "baseline_run_dir": str(run_dir),
                "saved_at": datetime.now(timezone.utc).isoformat(),
                "summary": summary,
                "config": config,
            }
            (baseline_dir / "baseline_pointer.json").write_text(
                json_dumps(pointer),
                encoding="utf-8",
            )
            paths["baseline_dir"] = baseline_dir

        return {
            "run_dir": str(run_dir),
            "paths": {key: str(value) for key, value in paths.items()},
            "summary": summary,
            "config": config,
            "rows": rows,
        }

    def _evaluate_one(self, question: EvaluationQuestion, *, top_k: int) -> dict[str, Any]:
        request_started = time.perf_counter()
        response = self.query_service.query(
            QueryRequest(question=question.question, top_k=top_k)
        )
        total_latency_ms = int((time.perf_counter() - request_started) * 1000)

        retrieved = [
            {
                "chunk_id": c.chunk_id,
                "document_id": c.metadata.get("document_id"),
                "source_id": c.source_id,
                "filename": c.metadata.get("filename"),
                "page_number": c.metadata.get("page_number"),
                "content": c.content,
                "score": c.score,
                "metadata": c.metadata,
            }
            for c in response.candidates
        ]
        flags = relevance_flags(
            retrieved,
            expected_document_id=question.expected_document_id,
            expected_filename=question.expected_filename,
            expected_page_numbers=question.expected_page_numbers,
            expected_chunk_ids=question.expected_chunk_ids,
        )

        contexts = [c.content for c in response.candidates]
        citations = [c.model_dump() for c in response.citations]

        correctness = answer_correctness(response.answer, question.reference_answer)
        faith = faithfulness(response.answer, contexts)
        cite = (
            citation_accuracy(
                citations,
                retrieved,
                expected_document_id=question.expected_document_id,
                expected_filename=question.expected_filename,
                expected_page_numbers=question.expected_page_numbers,
                expected_chunk_ids=question.expected_chunk_ids,
            )
            if question.answerable and not response.insufficient_evidence
            else (1.0 if (not question.answerable and response.insufficient_evidence) else 0.0)
        )
        insuff = insufficient_evidence_accuracy(
            answerable=question.answerable,
            predicted_insufficient=response.insufficient_evidence,
        )

        judge_result = {"enabled": False, "model": None, "correctness": None, "faithfulness": None}
        if self.use_llm_judge:
            judge_result = self.judge.judge(
                question=question.question,
                reference_answer=question.reference_answer,
                generated_answer=response.answer,
                contexts=contexts,
            )

        estimated_cost = estimate_cost(
            model_used=response.model_used,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
        )

        return {
            "question_id": question.question_id,
            "question": question.question,
            "category": question.category,
            "difficulty": question.difficulty,
            "answerable": question.answerable,
            "reference_answer": question.reference_answer,
            "generated_answer": response.answer,
            "insufficient_evidence": response.insufficient_evidence,
            "retrieved_document_ids": sorted(
                {str(h.get("document_id") or h.get("source_id")) for h in retrieved if h.get("document_id") or h.get("source_id")}
            ),
            "retrieved_chunk_ids": [str(h.get("chunk_id")) for h in retrieved],
            "retrieved_pages": [h.get("page_number") for h in retrieved],
            "expected_document_id": question.expected_document_id,
            "expected_filename": question.expected_filename,
            "expected_page_numbers": question.expected_page_numbers,
            "expected_chunk_ids": question.expected_chunk_ids,
            "hit_rate": hit_rate(flags),
            "recall_at_1": recall_at_k(
                retrieved,
                expected_document_id=question.expected_document_id,
                expected_filename=question.expected_filename,
                expected_page_numbers=question.expected_page_numbers,
                expected_chunk_ids=question.expected_chunk_ids,
                k=1,
            ),
            "recall_at_3": recall_at_k(
                retrieved,
                expected_document_id=question.expected_document_id,
                expected_filename=question.expected_filename,
                expected_page_numbers=question.expected_page_numbers,
                expected_chunk_ids=question.expected_chunk_ids,
                k=3,
            ),
            "recall_at_5": recall_at_k(
                retrieved,
                expected_document_id=question.expected_document_id,
                expected_filename=question.expected_filename,
                expected_page_numbers=question.expected_page_numbers,
                expected_chunk_ids=question.expected_chunk_ids,
                k=5,
            ),
            "precision_at_5": precision_at_k(flags, 5),
            "mrr": mean_reciprocal_rank(flags),
            "answer_correctness": correctness,
            "faithfulness": faith,
            "citation_accuracy": cite,
            "insufficient_evidence_accuracy": insuff,
            "retrieval_latency_ms": response.retrieval_latency_ms,
            "generation_latency_ms": response.generation_latency_ms,
            "total_latency_ms": total_latency_ms,
            "model_used": response.model_used,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "total_tokens": response.total_tokens,
            "estimated_cost_usd": estimated_cost,
            "judge_correctness": judge_result.get("correctness"),
            "judge_faithfulness": judge_result.get("faithfulness"),
            "judge_model": judge_result.get("model"),
        }

    def _summarize(self, rows: list[dict[str, Any]], *, total_ms: int) -> dict[str, Any]:
        latencies = [float(r["total_latency_ms"]) for r in rows]
        answerable_rows = [r for r in rows if r["answerable"]]
        unanswerable_rows = [r for r in rows if not r["answerable"]]
        return {
            "question_count": len(rows),
            "answerable_count": len(answerable_rows),
            "unanswerable_count": len(unanswerable_rows),
            "retrieval": {
                "hit_rate": aggregate_mean(r["hit_rate"] for r in answerable_rows),
                "recall_at_1": aggregate_mean(r["recall_at_1"] for r in answerable_rows),
                "recall_at_3": aggregate_mean(r["recall_at_3"] for r in answerable_rows),
                "recall_at_5": aggregate_mean(r["recall_at_5"] for r in answerable_rows),
                "precision_at_5": aggregate_mean(r["precision_at_5"] for r in answerable_rows),
                "mrr": aggregate_mean(r["mrr"] for r in answerable_rows),
            },
            "answer": {
                "correctness": aggregate_mean(r["answer_correctness"] for r in answerable_rows),
                "faithfulness": aggregate_mean(r["faithfulness"] for r in answerable_rows),
                "citation_accuracy": aggregate_mean(r["citation_accuracy"] for r in answerable_rows),
                "insufficient_evidence_accuracy": aggregate_mean(
                    r["insufficient_evidence_accuracy"] for r in rows
                ),
            },
            "latency_ms": {
                "average": aggregate_mean(latencies),
                "median": percentile(latencies, 50),
                "p50": percentile(latencies, 50),
                "p95": percentile(latencies, 95),
                "total_evaluation_ms": total_ms,
            },
            "cost": {
                "total_estimated_cost_usd": _sum_optional(r.get("estimated_cost_usd") for r in rows),
                "total_input_tokens": _sum_optional(r.get("input_tokens") for r in rows),
                "total_output_tokens": _sum_optional(r.get("output_tokens") for r in rows),
            },
        }

    def _build_config(
        self,
        *,
        dataset_path: Path,
        top_k: int,
        question_count: int,
        use_llm_judge: bool,
        ingest_meta: dict[str, Any] | None,
    ) -> dict[str, Any]:
        return {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "dataset_path": str(dataset_path),
            "dataset_version": settings.dataset_version,
            "question_count": question_count,
            "corpus_version": settings.corpus_version,
            "embedding_model": settings.text_embedding_model,
            "chunk_size_tokens": settings.chunk_size_tokens,
            "chunk_overlap_tokens": settings.chunk_overlap_tokens,
            "top_k": top_k,
            "min_retrieval_score": settings.min_retrieval_score,
            "llm_model": settings.llm_model,
            "llm_provider": settings.llm_provider or None,
            "prompt_version": settings.prompt_version,
            "qdrant_mode": settings.qdrant_mode,
            "use_llm_judge": use_llm_judge,
            "judge_model": self.judge.model if use_llm_judge else None,
            "ingest_meta": ingest_meta,
        }


def estimate_cost(
    *,
    model_used: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> float | None:
    if model_used in {None, "extractive-fallback"}:
        return 0.0 if model_used == "extractive-fallback" else None
    if input_tokens is None or output_tokens is None:
        return None
    in_rate = settings.llm_input_cost_per_1k
    out_rate = settings.llm_output_cost_per_1k
    if in_rate is None or out_rate is None:
        return None
    return (input_tokens / 1000.0) * in_rate + (output_tokens / 1000.0) * out_rate


def _sum_optional(values) -> float | int | None:
    total = 0
    seen = False
    for value in values:
        if value is None:
            continue
        total += value
        seen = True
    return total if seen else None


def json_dumps(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, indent=2)

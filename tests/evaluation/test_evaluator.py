from __future__ import annotations

import json
from pathlib import Path

from app.evaluation.evaluator import EvaluationRunner
from app.evaluation.reporter import write_evaluation_outputs
from app.schemas import CandidateResult, QueryRequest, QueryResponse


class FakeQueryService:
    def __init__(self):
        self.vector_store = object()
        self.encoder = object()
        self.llm = object()

    def query(self, payload: QueryRequest) -> QueryResponse:
        return QueryResponse(
            answer="Unit 7 may trip on high pressure when the condenser coil is blocked by debris.",
            uncertainty="medium",
            insufficient_evidence=False,
            citations=[],
            candidates=[
                CandidateResult(
                    chunk_id="doc:txt:p1:c0",
                    source_id="doc:txt",
                    source_type="document",
                    modality="text",
                    content="Unit 7 may trip on high pressure when the condenser coil is blocked by debris.",
                    score=0.9,
                    rank=1,
                    metadata={
                        "document_id": "doc:txt",
                        "filename": "sample_high_pressure.txt",
                        "page_number": 1,
                    },
                )
            ],
            retrieval_latency_ms=3,
            generation_latency_ms=1,
            model_used="extractive-fallback",
            input_tokens=None,
            output_tokens=None,
            total_tokens=None,
            estimated_cost_usd=0.0,
        )


def test_evaluator_writes_csv_and_json(tmp_path: Path):
    dataset = tmp_path / "questions.jsonl"
    dataset.write_text(
        json.dumps(
            {
                "question_id": "Q052",
                "question": "Why may unit 7 trip on high pressure?",
                "reference_answer": "Unit 7 may trip on high pressure when the condenser coil is blocked by debris.",
                "expected_document_id": "doc:txt",
                "expected_filename": "sample_high_pressure.txt",
                "expected_page_numbers": [1],
                "expected_chunk_ids": [],
                "category": "troubleshooting",
                "difficulty": "easy",
                "answerable": True,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    runner = EvaluationRunner(query_service=FakeQueryService(), use_llm_judge=False)
    result = runner.run(
        dataset,
        output_base=tmp_path / "results",
        top_k=5,
        label="unit",
        save_as_baseline=False,
        ingest_before_run=False,
    )
    assert Path(result["paths"]["csv"]).exists()
    assert Path(result["paths"]["summary"]).exists()
    assert Path(result["paths"]["config"]).exists()
    assert result["summary"]["question_count"] == 1
    assert result["rows"][0]["hit_rate"] == 1.0


def test_write_evaluation_outputs_schema(tmp_path: Path):
    paths = write_evaluation_outputs(
        output_dir=tmp_path,
        rows=[
            {
                "question_id": "Q1",
                "question": "q",
                "category": "equipment",
                "difficulty": "easy",
                "answerable": True,
                "reference_answer": "r",
                "generated_answer": "g",
                "insufficient_evidence": False,
                "retrieved_document_ids": ["doc:1"],
                "retrieved_chunk_ids": ["c1"],
                "retrieved_pages": [1],
                "expected_document_id": "doc:1",
                "expected_filename": "a.pdf",
                "expected_page_numbers": [1],
                "expected_chunk_ids": [],
                "hit_rate": 1.0,
                "recall_at_1": 1.0,
                "recall_at_3": 1.0,
                "recall_at_5": 1.0,
                "precision_at_5": 1.0,
                "mrr": 1.0,
                "answer_correctness": 0.5,
                "faithfulness": 0.5,
                "citation_accuracy": 0.0,
                "insufficient_evidence_accuracy": 1.0,
                "retrieval_latency_ms": 1,
                "generation_latency_ms": 1,
                "total_latency_ms": 2,
                "model_used": "extractive-fallback",
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "estimated_cost_usd": 0.0,
                "judge_correctness": None,
                "judge_faithfulness": None,
                "judge_model": None,
            }
        ],
        summary={"question_count": 1},
        config={"top_k": 5},
    )
    assert paths["csv"].exists()
    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert summary["question_count"] == 1

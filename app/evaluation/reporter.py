from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


CSV_FIELDS = [
    "question_id",
    "question",
    "category",
    "difficulty",
    "answerable",
    "reference_answer",
    "generated_answer",
    "insufficient_evidence",
    "retrieved_document_ids",
    "retrieved_chunk_ids",
    "retrieved_pages",
    "expected_document_id",
    "expected_filename",
    "expected_page_numbers",
    "expected_chunk_ids",
    "hit_rate",
    "recall_at_1",
    "recall_at_3",
    "recall_at_5",
    "precision_at_5",
    "mrr",
    "answer_correctness",
    "faithfulness",
    "citation_accuracy",
    "insufficient_evidence_accuracy",
    "retrieval_latency_ms",
    "generation_latency_ms",
    "total_latency_ms",
    "model_used",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "estimated_cost_usd",
    "judge_correctness",
    "judge_faithfulness",
    "judge_model",
]


def write_evaluation_outputs(
    *,
    output_dir: Path,
    rows: list[dict[str, Any]],
    summary: dict[str, Any],
    config: dict[str, Any],
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "evaluation_results.csv"
    summary_path = output_dir / "evaluation_summary.json"
    config_path = output_dir / "evaluation_config.json"

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            serialized = dict(row)
            for key in (
                "retrieved_document_ids",
                "retrieved_chunk_ids",
                "retrieved_pages",
                "expected_page_numbers",
                "expected_chunk_ids",
            ):
                value = serialized.get(key)
                if isinstance(value, (list, tuple, set)):
                    serialized[key] = "|".join(str(v) for v in value)
            writer.writerow(serialized)

    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return {
        "csv": csv_path,
        "summary": summary_path,
        "config": config_path,
    }


def make_run_directory(base_dir: Path, label: str | None = None) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"{stamp}_{label}" if label else stamp
    path = base_dir / name
    path.mkdir(parents=True, exist_ok=True)
    return path

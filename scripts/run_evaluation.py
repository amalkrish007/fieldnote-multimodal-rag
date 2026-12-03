from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Fieldnote Phase 2 RAG evaluation")
    parser.add_argument(
        "--dataset",
        default=str(ROOT / "data" / "evaluation" / "questions.jsonl"),
        help="Path to evaluation JSONL dataset",
    )
    parser.add_argument("--top-k", type=int, default=None, help="Override retrieval top_k")
    parser.add_argument("--question-id", action="append", default=None, help="Filter by question_id (repeatable)")
    parser.add_argument("--category", action="append", default=None, help="Filter by category (repeatable)")
    parser.add_argument("--difficulty", action="append", default=None, help="Filter by difficulty (repeatable)")
    parser.add_argument("--label", default=None, help="Optional label appended to results directory name")
    parser.add_argument("--save-baseline", action="store_true", help="Save this run as the official Phase 2 baseline")
    parser.add_argument("--ingest", action="store_true", help="Ingest manuals before evaluation")
    parser.add_argument(
        "--source-root",
        default=str(ROOT / "data" / "raw" / "manuals"),
        help="Corpus root used when --ingest is set",
    )
    parser.add_argument("--llm-judge", action="store_true", help="Enable optional LLM-as-a-judge scoring")
    parser.add_argument(
        "--disable-model-load",
        action="store_true",
        help="Use offline embedding fallback (FIELDNOTE_DISABLE_MODEL_LOAD=1)",
    )
    parser.add_argument(
        "--output-base",
        default=str(ROOT / "data" / "evaluation" / "results"),
        help="Base directory for timestamped evaluation runs",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.disable_model_load:
        os.environ["FIELDNOTE_DISABLE_MODEL_LOAD"] = "1"

    from app.evaluation.evaluator import EvaluationRunner

    runner = EvaluationRunner(use_llm_judge=args.llm_judge)
    result = runner.run(
        args.dataset,
        output_base=args.output_base,
        top_k=args.top_k,
        question_ids=args.question_id,
        categories=args.category,
        difficulties=args.difficulty,
        label=args.label or ("baseline" if args.save_baseline else None),
        save_as_baseline=args.save_baseline,
        ingest_before_run=args.ingest,
        source_root=args.source_root,
    )
    print(json.dumps({"run_dir": result["run_dir"], "summary": result["summary"], "paths": result["paths"]}, indent=2))


if __name__ == "__main__":
    main()

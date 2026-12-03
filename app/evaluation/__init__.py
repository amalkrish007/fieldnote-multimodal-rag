"""RAG evaluation framework."""

from .dataset import EvaluationQuestion, load_evaluation_dataset, validate_question
from .evaluator import EvaluationRunner
from .metrics import (
    answer_correctness,
    citation_accuracy,
    faithfulness,
    hit_rate,
    insufficient_evidence_accuracy,
    mean_reciprocal_rank,
    precision_at_k,
    recall_at_k,
)

__all__ = [
    "EvaluationQuestion",
    "EvaluationRunner",
    "load_evaluation_dataset",
    "validate_question",
    "hit_rate",
    "recall_at_k",
    "precision_at_k",
    "mean_reciprocal_rank",
    "answer_correctness",
    "faithfulness",
    "citation_accuracy",
    "insufficient_evidence_accuracy",
]

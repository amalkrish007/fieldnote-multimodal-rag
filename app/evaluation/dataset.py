from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Literal

from pydantic import BaseModel, Field, field_validator


Difficulty = Literal["easy", "medium", "hard"]
Category = Literal[
    "equipment",
    "troubleshooting",
    "electrical",
    "refrigeration",
    "maintenance",
    "unanswerable",
]


class EvaluationQuestion(BaseModel):
    question_id: str
    question: str
    reference_answer: str
    expected_document_id: str | None = None
    expected_filename: str | None = None
    expected_page_numbers: list[int] = Field(default_factory=list)
    expected_chunk_ids: list[str] = Field(default_factory=list)
    category: Category
    difficulty: Difficulty = "medium"
    answerable: bool = True

    @field_validator("question_id", "question", "reference_answer")
    @classmethod
    def non_empty(cls, value: str) -> str:
        if not str(value).strip():
            raise ValueError("field must be non-empty")
        return value.strip()

    @field_validator("expected_page_numbers")
    @classmethod
    def pages_positive(cls, values: list[int]) -> list[int]:
        for page in values:
            if int(page) < 1:
                raise ValueError("page numbers must be >= 1")
        return [int(p) for p in values]


def validate_question(record: dict[str, Any] | EvaluationQuestion) -> EvaluationQuestion:
    if isinstance(record, EvaluationQuestion):
        question = record
    else:
        question = EvaluationQuestion.model_validate(record)

    if question.answerable:
        if not question.expected_page_numbers and not question.expected_chunk_ids:
            raise ValueError(
                f"{question.question_id}: answerable questions require expected pages or chunk IDs"
            )
        if not question.expected_document_id and not question.expected_filename:
            raise ValueError(
                f"{question.question_id}: answerable questions require expected_document_id or expected_filename"
            )
    else:
        if question.category != "unanswerable":
            raise ValueError(f"{question.question_id}: unanswerable category required when answerable=false")
    return question


def load_evaluation_dataset(
    path: str | Path,
    *,
    question_ids: Iterable[str] | None = None,
    categories: Iterable[str] | None = None,
    difficulties: Iterable[str] | None = None,
) -> list[EvaluationQuestion]:
    dataset_path = Path(path)
    if not dataset_path.exists():
        raise FileNotFoundError(f"Evaluation dataset not found: {dataset_path}")

    id_filter = set(question_ids) if question_ids else None
    category_filter = set(categories) if categories else None
    difficulty_filter = set(difficulties) if difficulties else None

    questions: list[EvaluationQuestion] = []
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            raw = line.strip()
            if not raw:
                continue
            try:
                payload = json.loads(raw)
                question = validate_question(payload)
            except Exception as exc:
                raise ValueError(f"Invalid evaluation record at line {line_no}: {exc}") from exc

            if id_filter is not None and question.question_id not in id_filter:
                continue
            if category_filter is not None and question.category not in category_filter:
                continue
            if difficulty_filter is not None and question.difficulty not in difficulty_filter:
                continue
            questions.append(question)

    return questions

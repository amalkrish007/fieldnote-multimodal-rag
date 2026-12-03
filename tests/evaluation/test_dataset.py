from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.evaluation.dataset import load_evaluation_dataset, validate_question


def test_validate_answerable_question():
    question = validate_question(
        {
            "question_id": "T1",
            "question": "What refrigerant is used?",
            "reference_answer": "R-410A",
            "expected_document_id": "doc:abc",
            "expected_filename": "manual.pdf",
            "expected_page_numbers": [1],
            "expected_chunk_ids": [],
            "category": "refrigeration",
            "difficulty": "easy",
            "answerable": True,
        }
    )
    assert question.question_id == "T1"


def test_validate_unanswerable_requires_category(tmp_path: Path):
    with pytest.raises(ValueError):
        validate_question(
            {
                "question_id": "T2",
                "question": "Missing info?",
                "reference_answer": "Not in corpus",
                "category": "equipment",
                "difficulty": "easy",
                "answerable": False,
            }
        )


def test_load_evaluation_dataset_filters(tmp_path: Path):
    path = tmp_path / "q.jsonl"
    rows = [
        {
            "question_id": "A",
            "question": "Q A",
            "reference_answer": "Ans A",
            "expected_document_id": "doc:1",
            "expected_filename": "a.pdf",
            "expected_page_numbers": [1],
            "expected_chunk_ids": [],
            "category": "equipment",
            "difficulty": "easy",
            "answerable": True,
        },
        {
            "question_id": "B",
            "question": "Q B",
            "reference_answer": "Not present",
            "expected_document_id": None,
            "expected_filename": None,
            "expected_page_numbers": [],
            "expected_chunk_ids": [],
            "category": "unanswerable",
            "difficulty": "medium",
            "answerable": False,
        },
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    loaded = load_evaluation_dataset(path, categories=["unanswerable"])
    assert len(loaded) == 1
    assert loaded[0].question_id == "B"

from __future__ import annotations

from app.evaluation.metrics import (
    answer_correctness,
    citation_accuracy,
    faithfulness,
    hit_rate,
    insufficient_evidence_accuracy,
    mean_reciprocal_rank,
    precision_at_k,
    recall_at_k,
    relevance_flags,
)


def _hits():
    return [
        {"chunk_id": "c1", "document_id": "docA", "filename": "manual.pdf", "page_number": 10, "content": "alpha"},
        {"chunk_id": "c2", "document_id": "docA", "filename": "manual.pdf", "page_number": 11, "content": "beta"},
        {"chunk_id": "c3", "document_id": "docB", "filename": "other.pdf", "page_number": 1, "content": "gamma"},
    ]


def test_hit_rate_and_mrr():
    flags = relevance_flags(
        _hits(),
        expected_document_id="docA",
        expected_filename="manual.pdf",
        expected_page_numbers=[11],
        expected_chunk_ids=[],
    )
    assert flags == [False, True, False]
    assert hit_rate(flags) == 1.0
    assert mean_reciprocal_rank(flags) == 0.5


def test_recall_and_precision_at_k():
    hits = _hits()
    recall = recall_at_k(
        hits,
        expected_document_id="docA",
        expected_filename="manual.pdf",
        expected_page_numbers=[10, 11],
        expected_chunk_ids=[],
        k=2,
    )
    assert recall == 1.0
    flags = relevance_flags(
        hits,
        expected_document_id="docA",
        expected_filename="manual.pdf",
        expected_page_numbers=[10, 11],
        expected_chunk_ids=[],
    )
    assert precision_at_k(flags, 3) == 2 / 3


def test_answer_correctness_and_faithfulness():
    generated = "Replace the condenser fan motor and clear the coil fins."
    reference = "Replace the motor and clear the coil fins before resetting the pressure switch."
    score = answer_correctness(generated, reference)
    assert 0.0 < score <= 1.0
    faith = faithfulness(generated, ["condenser fan motor blocked coil fins"])
    assert faith > 0.0


def test_citation_accuracy():
    retrieved = _hits()
    citations = [
        {
            "chunk_id": "c2",
            "document_id": "docA",
            "title": "manual.pdf",
            "page_number": 11,
        }
    ]
    score = citation_accuracy(
        citations,
        retrieved,
        expected_document_id="docA",
        expected_filename="manual.pdf",
        expected_page_numbers=[11],
        expected_chunk_ids=["c2"],
    )
    assert score == 1.0


def test_insufficient_evidence_accuracy():
    assert insufficient_evidence_accuracy(answerable=False, predicted_insufficient=True) == 1.0
    assert insufficient_evidence_accuracy(answerable=True, predicted_insufficient=True) == 0.0

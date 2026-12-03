from __future__ import annotations

import re
from typing import Any, Iterable, Sequence

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "is",
    "are",
    "be",
    "by",
    "with",
    "that",
    "this",
    "from",
    "as",
    "at",
    "it",
    "if",
}


def _tokens(text: str) -> set[str]:
    return {tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS and len(tok) > 2}


def is_relevant_hit(
    hit: dict[str, Any],
    *,
    expected_document_id: str | None,
    expected_filename: str | None,
    expected_page_numbers: Sequence[int],
    expected_chunk_ids: Sequence[str],
) -> bool:
    chunk_id = str(hit.get("chunk_id") or "")
    if expected_chunk_ids and chunk_id in set(expected_chunk_ids):
        return True

    doc_id = str(hit.get("document_id") or hit.get("source_id") or "")
    filename = str(hit.get("filename") or (hit.get("metadata") or {}).get("filename") or "")
    page = hit.get("page_number")
    if page is None:
        page = (hit.get("metadata") or {}).get("page_number")

    doc_ok = False
    if expected_document_id and doc_id == expected_document_id:
        doc_ok = True
    if expected_filename and filename == expected_filename:
        doc_ok = True
    if not doc_ok:
        return False

    if expected_page_numbers:
        try:
            return int(page) in {int(p) for p in expected_page_numbers}
        except (TypeError, ValueError):
            return False
    return bool(expected_chunk_ids) is False and doc_ok


def relevance_flags(
    retrieved: Sequence[dict[str, Any]],
    *,
    expected_document_id: str | None,
    expected_filename: str | None,
    expected_page_numbers: Sequence[int],
    expected_chunk_ids: Sequence[str],
) -> list[bool]:
    return [
        is_relevant_hit(
            hit,
            expected_document_id=expected_document_id,
            expected_filename=expected_filename,
            expected_page_numbers=expected_page_numbers,
            expected_chunk_ids=expected_chunk_ids,
        )
        for hit in retrieved
    ]


def hit_rate(flags: Sequence[bool]) -> float:
    return 1.0 if any(flags) else 0.0


def recall_at_k(
    retrieved: Sequence[dict[str, Any]],
    *,
    expected_document_id: str | None,
    expected_filename: str | None,
    expected_page_numbers: Sequence[int],
    expected_chunk_ids: Sequence[str],
    k: int,
) -> float:
    expected_pages = {int(p) for p in expected_page_numbers}
    expected_chunks = set(expected_chunk_ids)
    if not expected_pages and not expected_chunks:
        return 0.0

    # Relevant "units" are pages when pages are provided, else chunk IDs.
    if expected_pages:
        relevant_total = len(expected_pages)
        found: set[int] = set()
        for hit in list(retrieved)[:k]:
            if is_relevant_hit(
                hit,
                expected_document_id=expected_document_id,
                expected_filename=expected_filename,
                expected_page_numbers=expected_page_numbers,
                expected_chunk_ids=expected_chunk_ids,
            ):
                page = hit.get("page_number")
                if page is None:
                    page = (hit.get("metadata") or {}).get("page_number")
                if page is not None:
                    found.add(int(page))
        return len(found) / relevant_total if relevant_total else 0.0

    relevant_total = len(expected_chunks)
    found_chunks = {
        str(hit.get("chunk_id"))
        for hit in list(retrieved)[:k]
        if str(hit.get("chunk_id")) in expected_chunks
    }
    return len(found_chunks) / relevant_total if relevant_total else 0.0


def precision_at_k(flags: Sequence[bool], k: int) -> float:
    subset = list(flags)[:k]
    if not subset:
        return 0.0
    return sum(1 for flag in subset if flag) / len(subset)


def mean_reciprocal_rank(flags: Sequence[bool]) -> float:
    for index, flag in enumerate(flags, start=1):
        if flag:
            return 1.0 / index
    return 0.0


def answer_correctness(generated: str, reference: str) -> float:
    """Token-overlap F1 between generated and reference answers (deterministic)."""
    gen = _tokens(generated)
    ref = _tokens(reference)
    if not gen and not ref:
        return 1.0
    if not gen or not ref:
        return 0.0
    overlap = len(gen & ref)
    precision = overlap / len(gen)
    recall = overlap / len(ref)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def faithfulness(generated: str, contexts: Sequence[str]) -> float:
    """Fraction of generated content tokens supported by retrieved context."""
    gen = _tokens(generated)
    if not gen:
        return 1.0
    context_tokens: set[str] = set()
    for ctx in contexts:
        context_tokens |= _tokens(ctx)
    if not context_tokens:
        return 0.0
    supported = len(gen & context_tokens)
    return supported / len(gen)


def citation_accuracy(
    citations: Sequence[dict[str, Any]],
    retrieved: Sequence[dict[str, Any]],
    *,
    expected_document_id: str | None,
    expected_filename: str | None,
    expected_page_numbers: Sequence[int],
    expected_chunk_ids: Sequence[str],
) -> float:
    if not citations:
        return 0.0

    retrieved_chunk_ids = {str(hit.get("chunk_id")) for hit in retrieved}
    scores: list[float] = []
    for citation in citations:
        checks: list[bool] = []
        chunk_id = citation.get("chunk_id")
        if chunk_id:
            checks.append(str(chunk_id) in retrieved_chunk_ids)
        page = citation.get("page_number")
        doc_id = citation.get("document_id") or citation.get("source_id")
        title = citation.get("title")

        exists = bool(chunk_id or doc_id or title)
        checks.append(exists)

        if expected_chunk_ids and chunk_id:
            checks.append(str(chunk_id) in set(expected_chunk_ids))
        if expected_page_numbers and page is not None:
            checks.append(int(page) in {int(p) for p in expected_page_numbers})
        if expected_document_id and doc_id:
            checks.append(str(doc_id) == expected_document_id)
        if expected_filename and title:
            checks.append(expected_filename in str(title) or str(title) == expected_filename)

        scores.append(sum(1 for c in checks if c) / len(checks) if checks else 0.0)
    return sum(scores) / len(scores)


def insufficient_evidence_accuracy(
    *,
    answerable: bool,
    predicted_insufficient: bool,
) -> float:
    """1.0 when refusal behavior matches ground-truth answerability."""
    expected_insufficient = not answerable
    return 1.0 if predicted_insufficient == expected_insufficient else 0.0


def percentile(values: Sequence[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    weight = rank - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def aggregate_mean(values: Iterable[float]) -> float | None:
    data = list(values)
    if not data:
        return None
    return sum(data) / len(data)

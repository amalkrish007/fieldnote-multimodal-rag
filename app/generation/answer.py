from __future__ import annotations

from typing import Any

from app.generation.llm import LLMClient

INSUFFICIENT_EVIDENCE_ANSWER = (
    "I cannot answer this from the available evidence. "
    "The retrieved corpus does not contain enough technical information "
    "to support a reliable conclusion."
)

SYSTEM_PROMPT = """You are Fieldnote, a careful technical assistant.
Answer ONLY using the provided evidence excerpts.
If the evidence is insufficient, say so clearly and do not invent facts.
Cite sources using [chunk_id] markers that appear in the evidence.
Never invent citations, page numbers, or document names."""


def _format_evidence(evidence: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for item in evidence:
        metadata = item.get("metadata") or {}
        page = metadata.get("page_number")
        doc = metadata.get("filename") or item.get("source_id") or "unknown"
        chunk_id = item.get("chunk_id", "unknown")
        header = f"[{chunk_id}] source={doc}"
        if page is not None:
            header += f" page={page}"
        blocks.append(f"{header}\n{item.get('content', '')}")
    return "\n\n---\n\n".join(blocks)


def _extractive_answer(question: str, evidence: list[dict[str, Any]]) -> tuple[str, str]:
    strongest = evidence[0]
    content = strongest.get("content", "")
    source = strongest.get("source_id", "unknown")
    chunk_id = strongest.get("chunk_id", "unknown")
    page = (strongest.get("metadata") or {}).get("page_number")
    prefix = f"Based on [{chunk_id}] ({source}"
    if page is not None:
        prefix += f", page {page}"
    prefix += ")"
    answer = (
        f"{prefix}: {content[:400].strip()}"
        " If additional evidence conflicts with this excerpt, treat the answer as provisional."
    )
    return answer, "medium"


def generate_answer(
    question: str,
    evidence: list[dict[str, Any]],
    *,
    llm: LLMClient | None = None,
    min_score: float | None = None,
) -> tuple[str, str, dict[str, Any]]:
    """Return (answer, uncertainty, meta). Never invents citations."""
    meta: dict[str, Any] = {"model_used": None, "insufficient_evidence": False}

    if not evidence:
        meta["insufficient_evidence"] = True
        meta["model_used"] = None
        return INSUFFICIENT_EVIDENCE_ANSWER, "high", meta

    top_score = float(evidence[0].get("score") or 0.0)
    if min_score is not None and top_score < min_score:
        meta["insufficient_evidence"] = True
        meta["model_used"] = None
        return INSUFFICIENT_EVIDENCE_ANSWER, "high", meta

    client = llm or LLMClient()
    user_prompt = (
        f"Question: {question}\n\n"
        f"Evidence:\n{_format_evidence(evidence)}\n\n"
        "Write a grounded answer with citations."
    )
    result = client.complete(system=SYSTEM_PROMPT, user=user_prompt)
    meta["model_used"] = result.get("model")
    meta["usage"] = result.get("usage") or {}

    text = result.get("text")
    if not text:
        answer, uncertainty = _extractive_answer(question, evidence)
        meta["model_used"] = "extractive-fallback"
        return answer, uncertainty, meta

    lowered = text.lower()
    if "cannot answer" in lowered or "insufficient" in lowered:
        meta["insufficient_evidence"] = True
        return text, "high", meta

    return text, "medium", meta

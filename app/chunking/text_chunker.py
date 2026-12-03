from __future__ import annotations

import re
from dataclasses import dataclass

from app.config import settings


@dataclass(frozen=True)
class TextChunk:
    text: str
    chunk_index: int
    token_estimate: int
    start_word: int
    end_word: int


_WORD_RE = re.compile(r"\S+")


def estimate_tokens(text: str) -> int:
    """Approximate token count using whitespace-separated words."""
    return max(1, len(_WORD_RE.findall(text))) if text.strip() else 0


def chunk_text(
    text: str,
    *,
    chunk_size_tokens: int | None = None,
    chunk_overlap_tokens: int | None = None,
) -> list[TextChunk]:
    """Split text into overlapping word-windows approximating token budgets."""
    size = chunk_size_tokens or settings.chunk_size_tokens
    overlap = chunk_overlap_tokens or settings.chunk_overlap_tokens
    if size <= 0:
        raise ValueError("chunk_size_tokens must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("chunk_overlap_tokens must be >= 0 and < chunk_size_tokens")

    cleaned = text.replace("\r\n", "\n").strip()
    if not cleaned:
        return []

    words = _WORD_RE.findall(cleaned)
    if not words:
        return []

    if len(words) <= size:
        joined = " ".join(words)
        return [
            TextChunk(
                text=joined,
                chunk_index=0,
                token_estimate=estimate_tokens(joined),
                start_word=0,
                end_word=len(words),
            )
        ]

    step = size - overlap
    chunks: list[TextChunk] = []
    start = 0
    index = 0
    while start < len(words):
        end = min(start + size, len(words))
        joined = " ".join(words[start:end])
        chunks.append(
            TextChunk(
                text=joined,
                chunk_index=index,
                token_estimate=estimate_tokens(joined),
                start_word=start,
                end_word=end,
            )
        )
        index += 1
        if end >= len(words):
            break
        start += step
    return chunks

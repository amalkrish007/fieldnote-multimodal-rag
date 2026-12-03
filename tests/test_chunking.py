from __future__ import annotations

from app.chunking.text_chunker import chunk_text, estimate_tokens


def test_chunk_text_respects_size_and_overlap():
    words = [f"w{i}" for i in range(120)]
    text = " ".join(words)
    chunks = chunk_text(text, chunk_size_tokens=50, chunk_overlap_tokens=10)
    assert len(chunks) >= 2
    assert chunks[0].token_estimate <= 50
    # Overlap means next window starts before previous end
    assert chunks[1].start_word == 40


def test_estimate_tokens_empty():
    assert estimate_tokens("") == 0
    assert estimate_tokens("one two three") == 3

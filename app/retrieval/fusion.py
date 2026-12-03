from __future__ import annotations

from collections import defaultdict


def reciprocal_rank_fusion(results_by_source: list[list[dict]], k: int = 60) -> list[dict]:
    rankings = defaultdict(float)
    for source_results in results_by_source:
        for rank, item in enumerate(source_results[:k], start=1):
            key = item["chunk_id"]
            rankings[key] += 1.0 / (60 + rank)
    merged = [{"chunk_id": key, "score": score} for key, score in rankings.items()]
    merged.sort(key=lambda x: x["score"], reverse=True)
    return merged


def deduplicate_candidates(candidates: list[dict]) -> list[dict]:
    unique: dict[str, dict] = {}
    for item in candidates:
        key = item.get("chunk_id") or f"{item.get('source_id')}:{item.get('content','')[:80]}"
        if key not in unique:
            unique[key] = item
    return sorted(unique.values(), key=lambda x: x.get("score", 0.0), reverse=True)

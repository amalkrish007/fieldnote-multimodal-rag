from __future__ import annotations

from typing import Any


class CrossEncoderReranker:
    def __init__(self, model_name: str | None = None):
        self.model_name = model_name
        self._model = None
        try:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(model_name or "cross-encoder/stsb-roberta-base")
        except Exception:  # pragma: no cover - fallback path
            self._model = None

    def rerank(self, query: str, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if self._model is None:
            for index, item in enumerate(candidates):
                item["rank"] = index + 1
                item["score"] = float(item.get("score", 0.0))
            return sorted(candidates, key=lambda x: x.get("score", 0.0), reverse=True)

        pairs = [(query, item.get("content", "")) for item in candidates]
        scores = self._model.predict(pairs)
        for item, score in zip(candidates, scores):
            item["score"] = float(score)
            item["rank"] = 0
        return sorted(candidates, key=lambda x: x.get("score", 0.0), reverse=True)

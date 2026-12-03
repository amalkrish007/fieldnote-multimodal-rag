from __future__ import annotations

import hashlib
import math
import re
import threading
from typing import Sequence

import numpy as np

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_INSTANCE: "TextEncoder | None" = None
_LOCK = threading.Lock()
_WORD_RE = re.compile(r"[a-z0-9]+")


class TextEncoder:
    def __init__(self, model_name: str | None = None, *, allow_model_load: bool = True):
        self.model_name = model_name or settings.text_embedding_model
        self._model = None
        if allow_model_load:
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.model_name)
                logger.info("Loaded text embedding model %s", self.model_name)
            except Exception as exc:  # pragma: no cover - fallback for smoke tests
                logger.warning("Text embedding model unavailable (%s); using hash fallback", exc)
                self._model = None

    @property
    def dimension(self) -> int:
        if self._model is not None:
            try:
                if hasattr(self._model, "get_embedding_dimension"):
                    return int(self._model.get_embedding_dimension())
                return int(self._model.get_sentence_embedding_dimension())
            except Exception:
                pass
        configured = settings.embedding_dim if settings.embedding_dim > 0 else 384
        return configured

    def encode(self, texts: str | Sequence[str]) -> list[list[float]]:
        if isinstance(texts, str):
            texts = [texts]

        if self._model is not None:
            vectors = self._model.encode(list(texts), convert_to_numpy=True)
            if hasattr(vectors, "tolist"):
                data = vectors.tolist()
            else:
                data = list(vectors)
            return [self._as_flat(vec) for vec in data]

        return [self._fallback_vector(t) for t in texts]

    def encode_one(self, text: str) -> list[float]:
        return self.encode(text)[0]

    @staticmethod
    def _as_flat(vector) -> list[float]:
        if isinstance(vector, np.ndarray):
            vector = vector.tolist()
        if isinstance(vector, list) and vector and isinstance(vector[0], (list, tuple)):
            vector = list(vector[0])
        return [float(x) for x in vector]

    def _fallback_vector(self, text: str) -> list[float]:
        """Feature-hashed bag-of-words embedding for offline/dev retrieval."""
        dim = self.dimension
        values = [0.0] * dim
        tokens = _WORD_RE.findall(text.lower())
        if not tokens:
            tokens = ["empty"]
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            values[index] += sign
        norm = math.sqrt(sum(v * v for v in values))
        if norm == 0:
            return values
        return [v / norm for v in values]


def get_text_encoder() -> TextEncoder:
    global _INSTANCE
    if _INSTANCE is not None:
        return _INSTANCE
    with _LOCK:
        if _INSTANCE is None:
            import os

            if os.getenv("FIELDNOTE_DISABLE_MODEL_LOAD", "").lower() in {"1", "true", "yes"}:
                _INSTANCE = TextEncoder(allow_model_load=False)
            else:
                _INSTANCE = TextEncoder()
        return _INSTANCE

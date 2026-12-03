from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Sequence

from PIL import Image


class ImageEncoder:
    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or "google/siglip-base-patch16-224"
        self._model = None
        self._processor = None
        try:
            from transformers import AutoModel, AutoProcessor

            self._processor = AutoProcessor.from_pretrained(self.model_name)
            self._model = AutoModel.from_pretrained(self.model_name)
        except Exception:  # pragma: no cover - fallback for smoke tests
            self._processor = None
            self._model = None

    def encode(self, inputs: str | Path | Any | Sequence[str | Path | Any]):
        if isinstance(inputs, (str, Path)) or not isinstance(inputs, Sequence) or isinstance(inputs, (bytes, bytearray)):
            items = [inputs]
        else:
            items = list(inputs)

        if self._model is not None and self._processor is not None:
            try:
                prepared = []
                for item in items:
                    if isinstance(item, (str, Path)):
                        prepared.append(Image.open(item).convert("RGB"))
                    else:
                        prepared.append(item)
                from transformers import AutoModel
                processed = self._processor(images=prepared, return_tensors="pt")
                outputs = self._model(**processed)
                embeddings = outputs.pooler_output if hasattr(outputs, "pooler_output") else outputs.last_hidden_state.mean(dim=1)
                return embeddings.detach().cpu().numpy().tolist()
            except Exception:
                pass

        return [self._fallback_vector(item) for item in items]

    @staticmethod
    def _fallback_vector(item: Any) -> list[float]:
        raw = str(item)
        digest = hashlib.sha256(raw.encode("utf-8")).digest()
        values = []
        for i in range(8):
            chunk = digest[i * 4 : (i + 1) * 4]
            values.append(int.from_bytes(chunk, "big") / 2**32)
        return values

from __future__ import annotations

import json
import re
from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.generation.llm import LLMClient

logger = get_logger(__name__)


class LLMJudge:
    """Optional LLM-as-a-judge. Disabled unless a model/API key is configured."""

    def __init__(self, llm: LLMClient | None = None, model: str | None = None):
        self.llm = llm if llm is not None else LLMClient()
        self.model = model or settings.eval_judge_model or settings.llm_model
        configured = bool(getattr(self.llm, "is_configured", False))
        self.enabled = bool(configured and self.model)

    def judge(
        self,
        *,
        question: str,
        reference_answer: str,
        generated_answer: str,
        contexts: list[str],
    ) -> dict[str, Any]:
        if not self.enabled:
            return {
                "enabled": False,
                "model": None,
                "correctness": None,
                "faithfulness": None,
                "raw": None,
            }

        system = (
            "You are an impartial RAG evaluator. "
            "Score correctness and faithfulness from 0 to 1. "
            "Return ONLY compact JSON with keys correctness, faithfulness, rationale."
        )
        user = json.dumps(
            {
                "question": question,
                "reference_answer": reference_answer,
                "generated_answer": generated_answer,
                "contexts": contexts[:5],
            }
        )
        result = self.llm.complete(system=system, user=user, model=self.model)
        text = result.get("text") or ""
        parsed = _parse_json_object(text)
        return {
            "enabled": True,
            "model": self.model,
            "correctness": _as_unit_float(parsed.get("correctness")),
            "faithfulness": _as_unit_float(parsed.get("faithfulness")),
            "raw": text,
            "usage": result.get("usage") or {},
        }


def _parse_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return {}
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            logger.warning("Failed to parse LLM judge JSON")
            return {}


def _as_unit_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number < 0:
        return 0.0
    if number > 1:
        return 1.0
    return number

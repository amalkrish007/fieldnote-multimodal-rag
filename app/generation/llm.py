from __future__ import annotations

import os
from typing import Any

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMClient:
    """Thin LiteLLM wrapper with a safe local fallback when no key is configured."""

    def __init__(self):
        self.model = settings.llm_model or settings.llm_small_model
        self.api_key = settings.llm_api_key or os.getenv("OPENAI_API_KEY", "")
        if self.api_key and not os.getenv("OPENAI_API_KEY"):
            os.environ["OPENAI_API_KEY"] = self.api_key

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.model)

    def complete(self, *, system: str, user: str, model: str | None = None) -> dict[str, Any]:
        selected = model or self.model
        if not self.is_configured:
            return {
                "text": None,
                "model": "extractive-fallback",
                "configured": False,
                "usage": {},
            }

        try:
            from litellm import completion

            response = completion(
                model=selected,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
            )
            choice = response.choices[0].message.content or ""
            usage = getattr(response, "usage", None)
            usage_dict = {}
            if usage is not None:
                usage_dict = {
                    "prompt_tokens": getattr(usage, "prompt_tokens", None),
                    "completion_tokens": getattr(usage, "completion_tokens", None),
                    "total_tokens": getattr(usage, "total_tokens", None),
                }
            return {
                "text": choice.strip(),
                "model": selected,
                "configured": True,
                "usage": usage_dict,
            }
        except Exception as exc:
            logger.warning("LLM completion failed (%s); using extractive fallback", exc)
            return {
                "text": None,
                "model": "extractive-fallback",
                "configured": True,
                "error": str(exc),
                "usage": {},
            }

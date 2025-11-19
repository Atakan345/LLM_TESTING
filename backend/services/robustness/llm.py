"""LLM client helpers dedicated to the robustness module."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from backend.tests.openrouter import generate_with_openrouter, OpenRouterError


class LLMGenerationError(RuntimeError):
    """Raised when the LLM cannot provide an answer."""


class BaseLLMClient(Protocol):
    """Minimal interface expected by the robustness pipeline."""

    def generate(self, prompt: str) -> str:  # pragma: no cover - protocol definition
        ...


@dataclass(slots=True)
class OpenRouterLLMClient:
    """Thin adapter around ``generate_with_openrouter``.

    Keeping the adapter thin helps with testing and keeps the core pipeline
    independent from the actual transport implementation.
    """

    model: str
    api_key: str
    url: str
    temperature: float | None = None
    max_tokens: int | None = None

    def generate(self, prompt: str) -> str:
        text = (prompt or "").strip()
        if not text:
            raise LLMGenerationError("Prompt is required for LLM generation")

        try:
            response = generate_with_openrouter(
                model=self.model,
                prompt=text,
                api_key=self.api_key,
                url=self.url,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        except OpenRouterError as exc:  # pragma: no cover - network guarded in tests
            raise LLMGenerationError(str(exc)) from exc

        cleaned = (response or "").strip()
        if not cleaned:
            raise LLMGenerationError("LLM returned an empty response")
        return cleaned


__all__ = ["BaseLLMClient", "OpenRouterLLMClient", "LLMGenerationError"]

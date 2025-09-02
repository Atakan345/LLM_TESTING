# backend/integrations/llm_client.py
from __future__ import annotations

import os
import requests
from typing import Any, Dict


# Defaults and env overrides
OPENROUTER_URL = os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
OPENROUTER_APP_URL = os.getenv("OPENROUTER_APP_URL", os.getenv("APP_URL", "http://localhost"))
OPENROUTER_APP_TITLE = os.getenv("OPENROUTER_APP_TITLE", os.getenv("APP_NAME", "LLM QA Runner"))


class LLMClient:
    def generate(self, prompt: str, model: str, temperature=0, top_p=1, seed=None) -> str:  # pragma: no cover
        raise NotImplementedError


class OpenRouterClient(LLMClient):
    def __init__(self, api_key: str):
        self.api_key = api_key

    def generate(self, prompt: str, model: str, temperature=0, top_p=1, seed=None) -> str:
        # Allow common aliases without provider prefix, e.g. "gpt-3.5-turbo"
        model = self._canonical_model(model)
        # Required/strongly recommended headers for OpenRouter (avoid 403/rate limiting)
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": OPENROUTER_APP_URL,
            "X-Title": OPENROUTER_APP_TITLE,
        }
        body: Dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": float(temperature),
            "top_p": float(top_p),
        }
        if seed is not None:
            body["seed"] = int(seed)

        try:
            r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=60)
            # Try to surface meaningful error messages
            if r.status_code >= 400:
                msg = r.text
                try:
                    err = r.json()
                    msg = err.get("error", {}).get("message") or err.get("message") or msg
                except Exception:
                    pass
                r.raise_for_status()
            data = r.json()
            content = (
                (data.get("choices") or [{}])[0]
                .get("message", {})
                .get("content", "")
            )
            return (content or "").strip()
        except requests.RequestException as e:
            # Propagate a concise, informative error up to test layer
            raise RuntimeError(f"OpenRouter request failed: {e}") from e

    @staticmethod
    def _canonical_model(model: str) -> str:
        """
        Normalize a few common aliases to OpenRouter model IDs while keeping
        user-specified IDs untouched. If the model already contains a slash,
        we assume it's a full OpenRouter ID and return as-is.
        """
        m = (model or "").strip()
        if "/" in m:
            return m
        ml = m.lower()
        # Basic OpenAI conveniences
        if ml.startswith("gpt-3.5"):
            return f"openai/{m}"
        if ml.startswith("gpt-4"):
            return f"openai/{m}"
        if ml.startswith("gpt4"):
            return "openai/gpt-4"
        # Leave unknowns unchanged; OpenRouter will validate
        return m


def get_llm(api_key: str) -> LLMClient:
    """
    Factory for an LLM client. Currently returns OpenRouter client.
    Frontend provides API key; server-side requests include app headers.
    """
    return OpenRouterClient(api_key)

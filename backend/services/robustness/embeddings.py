"""Embedding helpers dedicated to robustness scoring."""

from __future__ import annotations

import logging
import re
from typing import Callable, Iterable

import numpy as np

try:  # pragma: no cover - heavy dependency is optional during tests
    from backend.core import similarity as similarity_utils
except Exception:  # pylint: disable=broad-except
    similarity_utils = None  # type: ignore

logger = logging.getLogger(__name__)


class SentenceEmbeddingService:
    """Produces normalized embeddings and cosine similarities.

    The service attempts to use the project's shared SentenceTransformer-based
    pipeline. If that import fails (e.g., not installed in the execution
    environment), it falls back to a hashed bag-of-words representation so that
    robustness scoring still works in degraded environments.
    """

    _FALLBACK_DIM = 64

    def __init__(self) -> None:
        self._embed_fn: Callable[[Iterable[str]], np.ndarray] | None = None
        if similarity_utils is not None:
            self._embed_fn = getattr(similarity_utils, "_embed", None)

    def embed(self, text: str) -> np.ndarray:
        normalized = (text or "").strip()
        if not normalized:
            return self._zero_vector()

        if self._embed_fn is not None:
            try:
                arr = self._embed_fn([normalized])  # type: ignore[index]
                if isinstance(arr, np.ndarray) and arr.size:
                    return arr[0]
            except Exception as exc:  # pragma: no cover - logged for diagnostics
                logger.warning("SBERT embedding failed, falling back: %s", exc)
                self._embed_fn = None

        return self._fallback_embed(normalized)

    def similarity(self, base: np.ndarray, other: np.ndarray) -> float:
        vec_a = self._ensure_vector(base)
        vec_b = self._ensure_vector(other)
        norm_a = float(np.linalg.norm(vec_a))
        norm_b = float(np.linalg.norm(vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        cosine = float(np.dot(vec_a, vec_b) / (norm_a * norm_b))
        cosine = max(-1.0, min(1.0, cosine))
        # Map [-1, 1] to [0, 1] as requested by product requirements.
        return round(0.5 * (cosine + 1.0), 4)

    def _fallback_embed(self, text: str) -> np.ndarray:
        vec = np.zeros(self._FALLBACK_DIM, dtype=np.float32)
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            idx = hash(token) % self._FALLBACK_DIM
            vec[idx] += 1.0
        return self._normalize(vec)

    def _zero_vector(self) -> np.ndarray:
        return np.zeros(self._FALLBACK_DIM, dtype=np.float32)

    @staticmethod
    def _normalize(vec: np.ndarray) -> np.ndarray:
        norm = float(np.linalg.norm(vec))
        if norm == 0.0:
            return vec
        return vec / norm

    def _ensure_vector(self, value: np.ndarray | None) -> np.ndarray:
        if value is None:
            return self._zero_vector()
        if not isinstance(value, np.ndarray):
            try:
                value = np.asarray(value, dtype=np.float32)
            except Exception:  # pragma: no cover - guard against malformed inputs
                return self._zero_vector()
        return value


__all__ = ["SentenceEmbeddingService"]

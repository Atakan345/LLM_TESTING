# backend/app/core/similarity.py
"""
Unified similarity utilities (single file).
Exposes two metrics:
- semantic_similarity(text1, text2): SBERT cosine (meaning-level)
- jaccard_similarity(text1, text2): token-level Jaccard (NLTK)

Env override for SBERT model: SIM_MODEL_NAME
GPU auto-pick (CUDA if available).
"""

from __future__ import annotations
import os
from typing import Sequence, Union, Dict

import numpy as np

# --- SBERT setup (singleton, GPU-aware) ---
from sentence_transformers import SentenceTransformer

_SIM_MODEL_NAME = os.getenv("SIM_MODEL_NAME", "sentence-transformers/all-mpnet-base-v2")

try:
    import torch  # type: ignore
    _DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
except Exception:
    _DEVICE = "cpu"

_SbertModel: SentenceTransformer | None = None

def _get_sbert() -> SentenceTransformer:
    global _SbertModel
    if _SbertModel is None:
        _SbertModel = SentenceTransformer(_SIM_MODEL_NAME, device=_DEVICE)
    return _SbertModel

def _embed(texts: Union[str, Sequence[str]]) -> np.ndarray:
    """
    Convert text(s) to L2-normalized embeddings; np.ndarray shape [n, d].
    Dot product == cosine because of normalization.
    """
    model = _get_sbert()
    if isinstance(texts, str):
        texts = [texts]
    texts = list(texts)
    if not texts:
        dim = model.get_sentence_embedding_dimension()
        return np.empty((0, dim), dtype=np.float32)

    embs = model.encode(
        texts,
        convert_to_tensor=True,
        normalize_embeddings=True,   # critical: dot == cosine
        show_progress_bar=False,
        device=_DEVICE,
    )
    return embs.detach().cpu().numpy()

def semantic_similarity(text1: str, text2: str) -> float:
    """Cosine similarity via SBERT embeddings (≈ meaning-level, 0..1)."""
    if not text1 or not text2:
        return 0.0
    e = _embed([text1, text2])
    # vectors already L2-normalized -> cosine == dot
    return float(np.dot(e[0], e[1]))

def semantic_cosine_matrix(texts_a: Sequence[str], texts_b: Sequence[str]) -> np.ndarray:
    """Fast A x B cosine matrix using SBERT (each entry is a cosine score)."""
    EA = _embed(texts_a)  # [m, d]
    EB = _embed(texts_b)  # [n, d]
    return EA @ EB.T

# --- Jaccard (token-level) ---
import nltk
try:
    nltk.data.find("tokenizers/punkt")
except LookupError:
    # first run only
    nltk.download("punkt")

def jaccard_similarity(text1: str, text2: str) -> float:
    """Jaccard similarity over token sets (0..1)."""
    words1 = set(nltk.word_tokenize((text1 or "").lower()))
    words2 = set(nltk.word_tokenize((text2 or "").lower()))
    if not words1 and not words2:
        return 0.0
    return len(words1 & words2) / len(words1 | words2)

# --- Convenience helper ---
def compare_both(text1: str, text2: str) -> Dict[str, float]:
    """Return both metrics together."""
    return {
        "semantic_cosine": semantic_similarity(text1, text2),
        "jaccard": jaccard_similarity(text1, text2),
    }

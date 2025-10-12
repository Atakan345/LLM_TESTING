# backend/core/similarity.py
"""
Unified similarity utilities, including lexical, semantic, and summarization metrics.
"""

from __future__ import annotations
import os
from typing import Sequence, Union, Dict

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
import nltk

# --- Environment and Device Setup ---
_SIM_MODEL_NAME = os.getenv("SIM_MODEL_NAME", "sentence-transformers/all-mpnet-base-v2")
_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# --- Model Singletons ---
_SbertModel: SentenceTransformer | None = None
_RougeScorer = None # Lazy loaded

def _get_sbert() -> SentenceTransformer:
    """Initializes and returns the SBERT model singleton."""
    global _SbertModel
    if _SbertModel is None:
        _SbertModel = SentenceTransformer(_SIM_MODEL_NAME, device=_DEVICE)
    return _SbertModel

def _get_rouge_scorer():
    """Initializes and returns the ROUGE scorer singleton."""
    global _RougeScorer
    if _RougeScorer is None:
        from rouge_score import rouge_scorer
        _RougeScorer = rouge_scorer.RougeScorer(['rouge1', 'rouge2', 'rougeL'], use_stemmer=True)
    return _RougeScorer

# --- NLTK Setup ---
try:
    nltk.data.find("tokenizers/punkt")
except LookupError:
    nltk.download("punkt")

# --- Core Metric Implementations ---

def _embed(texts: Union[str, Sequence[str]]) -> np.ndarray:
    """Converts text(s) to L2-normalized embeddings."""
    model = _get_sbert()
    if isinstance(texts, str):
        texts_list = [texts]
    else:
        texts_list = list(texts)

    if len(texts_list) == 0:
        dim = model.get_sentence_embedding_dimension()
        return np.empty((0, dim), dtype=np.float32)
    
    embs = model.encode(
        texts_list,
        convert_to_tensor=True,
        normalize_embeddings=True,
        show_progress_bar=False,
        device=_DEVICE,
    )
    return embs.detach().cpu().numpy()

def semantic_similarity(text1: str, text2: str) -> float:
    """Cosine similarity via SBERT embeddings (meaning-level)."""
    if not text1 and not text2:
        return 1.0
    if not text1 or not text2:
        return 0.0
    embeddings = _embed([text1, text2])
    if embeddings.shape[0] < 2:
        return 0.0
    return float(np.dot(embeddings[0], embeddings[1]))

def jaccard_similarity(text1: str, text2: str) -> float:
    """Jaccard similarity over token sets (lexical-level)."""
    words1 = set(nltk.word_tokenize((text1 or "").lower()))
    words2 = set(nltk.word_tokenize((text2 or "").lower()))
    if not words1 and not words2:
        return 1.0 if not words1 and not words2 else 0.0
    return len(words1 & words2) / len(words1 | words2)

def rouge_score(summary: str, reference: str) -> Dict[str, float]:
    """Calculates ROUGE-1, ROUGE-2, and ROUGE-L F1-scores."""
    scorer = _get_rouge_scorer()
    scores = scorer.score(reference, summary)
    return {
        'rouge1_f1': scores['rouge1'].fmeasure,
        'rouge2_f1': scores['rouge2'].fmeasure,
        'rougeL_f1': scores['rougeL'].fmeasure,
    }

def bert_score(summary: str, reference: str) -> Dict[str, float]:
    """Calculates BERTScore Precision, Recall, and F1."""
    from bert_score import score as bert_score_calculator
    P, R, F1 = bert_score_calculator(
        [summary], [reference], lang="en", verbose=False, device=_DEVICE
    )
    return {
        'bert_precision': P.mean().item(),
        'bert_recall': R.mean().item(),
        'bert_f1': F1.mean().item(),
    }

# --- Convenience Helpers ---

def compare_lexical_semantic(text1: str, text2: str) -> Dict[str, float]:
    """Returns a dictionary of standard lexical and semantic scores."""
    return {
        "semantic_cosine": semantic_similarity(text1, text2),
        "jaccard": jaccard_similarity(text1, text2),
    }

def compare_summarization(summary: str, reference: str) -> Dict[str, float]:
    """Returns a dictionary of summarization evaluation scores."""
    scores = {}
    scores.update(rouge_score(summary, reference))
    scores.update(bert_score(summary, reference))
    return scores

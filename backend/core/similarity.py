# backend/core/similarity.py
"""
Unified similarity utilities, including lexical, semantic, and summarization metrics.
"""

from __future__ import annotations
import logging
import os
from typing import Dict, Optional, Sequence, Union

import nltk
import numpy as np
import torch


logger = logging.getLogger(__name__)

# --- Environment and Device Setup ---
_SIM_MODEL_NAME = os.getenv("SIM_MODEL_NAME", "sentence-transformers/all-mpnet-base-v2")
_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
_SUMMAC_ENABLED = os.getenv("SUMMAC_ENABLE", "1").lower() not in {"0", "false", "no"}

# --- Model Singletons ---
_SbertModel: SentenceTransformer | None = None
_RougeScorer = None  # Lazy loaded
_SummacScorer = None  # Lazy loaded
_SummacLoadAttempted = False


def _get_sbert() -> SentenceTransformer:
    """Initializes and returns the SBERT model singleton."""
    global _SbertModel
    if _SbertModel is None:
        from sentence_transformers import SentenceTransformer
        _SbertModel = SentenceTransformer(_SIM_MODEL_NAME, device=_DEVICE)
    return _SbertModel


def _get_rouge_scorer():
    """Initializes and returns the ROUGE scorer singleton."""
    global _RougeScorer
    if _RougeScorer is None:
        from rouge_score import rouge_scorer

        _RougeScorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeL"], use_stemmer=True)
    return _RougeScorer


def _get_summac_scorer():
    """Initializes and returns the SummaCZS scorer singleton if enabled."""
    global _SummacScorer, _SummacLoadAttempted
    if not _SUMMAC_ENABLED:
        return None

    if _SummacScorer is not None:
        return _SummacScorer

    if _SummacLoadAttempted:
        return None

    _SummacLoadAttempted = True
    try:
        from summac.model_summac import SummaCZS
    except ImportError:  # pragma: no cover - defensive guard if optional dep missing
        logger.warning("SummaCZS could not be imported; factuality scores disabled.")
        return None

    granularity = os.getenv("SUMMAC_GRANULARITY", "sentence")
    model_name = os.getenv("SUMMAC_MODEL_NAME", "mnli")
    device = os.getenv("SUMMAC_DEVICE_OVERRIDE") or _DEVICE
    _SummacScorer = SummaCZS(granularity=granularity, model_name=model_name, device=device)
    return _SummacScorer


# --- NLTK Setup ---
try:
    nltk.data.find("tokenizers/punkt")
except LookupError:  # pragma: no cover - download path is environment-specific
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
        "rouge1_f1": scores["rouge1"].fmeasure,
        "rouge2_f1": scores["rouge2"].fmeasure,
        "rougeL_f1": scores["rougeL"].fmeasure,
    }


def bert_score(summary: str, reference: str) -> Dict[str, float]:
    """Calculates BERTScore Precision, Recall, and F1."""
    from bert_score import score as bert_score_calculator

    P, R, F1 = bert_score_calculator(
        [summary],
        [reference],
        lang="en",
        verbose=False,
        device=_DEVICE,
    )
    return {
        "bert_precision": P.mean().item(),
        "bert_recall": R.mean().item(),
        "bert_f1": F1.mean().item(),
    }


def _summac_sentence_scores(image, *, op1: str, use_ent: bool, use_con: bool) -> np.ndarray:
    """
    Derive per-summary-sentence SummaC scores from an image tensor.
    """
    if image is None or len(image.shape) != 3 or image.shape[1] == 0 or image.shape[2] == 0:
        return np.array([], dtype=np.float32)

    ent_matrix = image[0]
    con_matrix = image[1]

    if op1 == "mean":
        ent_scores = np.mean(ent_matrix, axis=0)
        con_scores = np.mean(con_matrix, axis=0)
    elif op1 == "min":
        ent_scores = np.min(ent_matrix, axis=0)
        con_scores = np.min(con_matrix, axis=0)
    else:  # default: max
        ent_scores = np.max(ent_matrix, axis=0)
        con_scores = np.max(con_matrix, axis=0)

    scores = np.zeros_like(ent_scores)
    if use_ent and use_con:
        scores = ent_scores - con_scores
    elif use_ent:
        scores = ent_scores
    elif use_con:
        scores = 1.0 - con_scores

    return scores


def summac_score(summary: str, source_document: str) -> Dict[str, float]:
    """Calculates SummaCZS factual consistency scores."""
    if not summary or not source_document:
        return {}

    scorer = _get_summac_scorer()
    if scorer is None:
        return {}

    try:
        results = scorer.score(
            [source_document],
            [summary],
            batch_size=int(os.getenv("SUMMAC_BATCH_SIZE", "16")),
        )
    except Exception as exc:  # pragma: no cover - propagate up for logging
        raise exc

    if not results or not results.get("scores"):
        return {}

    score_value = float(results["scores"][0])
    scores: Dict[str, float] = {"summac_macro": score_value}

    images = results.get("images") or []
    if images:
        image = images[0]
        sent_scores = _summac_sentence_scores(
            image,
            op1=getattr(scorer, "op1", "max"),
            use_ent=getattr(scorer, "use_ent", True),
            use_con=getattr(scorer, "use_con", True),
        )
        if sent_scores.size > 0:
            scores["summac_micro"] = float(np.min(sent_scores))

    return scores


# --- Convenience Helpers ---

def compare_lexical_semantic(text1: str, text2: str) -> Dict[str, float]:
    """Returns a dictionary of standard lexical and semantic scores."""
    return {
        "semantic_cosine": semantic_similarity(text1, text2),
        "jaccard": jaccard_similarity(text1, text2),
    }


def compare_summarization(
    summary: str,
    reference: Optional[str],
    *,
    source_text: Optional[str] = None,
) -> Dict[str, float]:
    """Returns a dictionary of summarization evaluation scores."""
    scores: Dict[str, float] = {}

    if reference:
        scores.update(rouge_score(summary, reference))
        scores.update(bert_score(summary, reference))

    if source_text:
        try:
            scores.update(summac_score(summary, source_text))
        except Exception as exc:  # pragma: no cover - defensive logging for edge cases
            logger.exception("SummaC scoring failed: %s", exc)

    return scores

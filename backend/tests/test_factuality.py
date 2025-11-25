"""
Retrieval-based factuality scoring helpers.

This module provides a small pipeline for computing a retrieval-backed factuality
score for large language model answers. The pipeline performs four high-level
steps:

1. Extract factual claims from a model answer.
2. Retrieve supporting evidence snippets from Wikipedia.
3. Compare each claim with the retrieved evidence using semantic similarity and
   natural-language inference (entailment).
4. Aggregate the per-claim scores into a single factuality score.

Each step is exposed through a dedicated function so the pipeline can be
integrated into existing services or orchestrators with minimal work.
"""

from __future__ import annotations

import html
import logging
import re
from dataclasses import asdict, dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import json
import time
import requests

from backend.tests.common import wrap_result
from backend.tests.openrouter import (
    OpenRouterError,
    chat_with_openrouter,
    generate_with_openrouter,
)
from backend.services.llm_judge import JudgeResult, build_judge_messages, parse_judge_response
from evaluate import load as load_metric

logger = logging.getLogger(__name__)




@dataclass
class EvidenceSnippet:
    """Container for information retrieved from an external knowledge source."""

    title: str
    snippet: str
    url: Optional[str] = None
    score: Optional[float] = None


@dataclass
class ClaimCheckResult:
    """Represents the comparison result between a claim and an evidence snippet."""

    claim: str
    evidence_snippet: str
    semantic_similarity: Optional[float]
    entailment_confidence: Optional[float]
    verdict: str
    source_title: Optional[str] = None
    source_url: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable representation."""
        payload = asdict(self)
        payload["claim_score"] = self.claim_score
        return payload

    @property
    def claim_score(self) -> Optional[float]:
        """Average the similarity and entailment scores when both are available."""
        if self.semantic_similarity is None and self.entailment_confidence is None:
            return None
        if self.semantic_similarity is None:
            return self.entailment_confidence
        if self.entailment_confidence is None:
            return self.semantic_similarity
        return (self.semantic_similarity + self.entailment_confidence) / 2.0


def _load_spacy_model(model_name: str = "en_core_web_sm"):
    """
    Load the required spaCy model or raise immediately if unavailable.
    """
    try:
        import spacy
        return spacy.load(model_name)  # type: ignore[no-any-return]
    except Exception as exc:  # pragma: no cover - model download optional
        raise RuntimeError(
            f"spaCy model '{model_name}' could not be loaded. "
            "Install it with `python -m spacy download en_core_web_sm`."
        ) from exc


def extract_claims(
    question: str,
    answer: str,
    *,
    nlp_model: Any = None,
    max_claims: int = 5,
) -> List[str]:
    """
    Extract candidate factual claims from an LLM answer.
    """
    if not answer or not answer.strip():
        return []

    nlp = nlp_model or _load_spacy_model()
    claims: List[str] = []

    doc = nlp(answer)
    for sent in doc.sents:
        sent_text = sent.text.strip()
        if not sent_text:
            continue
        if _looks_like_claim(sent_text):
            claims.append(sent_text)
        if len(claims) >= max_claims:
            break

    return claims


def _looks_like_claim(sentence: str) -> bool:
    """Heuristic filter to keep sentences that resemble factual statements."""
    if not sentence:
        return False
    lowered = sentence.lower()
    if sentence.endswith("?"):
        return False
    if any(word in lowered for word in ("i think", "i believe", "maybe", "possibly")):
        return False
    return bool(re.search(r"\b(is|are|was|were|has|have|had|did|does|contains)\b", lowered))


WIKIPEDIA_HEADERS = {
    "User-Agent": "LLMTesting/1.0 (+https://example.com/contact)"
}


def retrieve_evidence(
    claim: str,
    *,
    max_snippets: int = 3,
    session: Optional[requests.Session] = None,
    language: str = "en",
    reference: str = "",
) -> List[EvidenceSnippet]:
    """
    Retrieve supporting evidence snippets for a claim via the Wikipedia API.

    Parameters
    ----------
    claim:
        The factual claim for which supporting evidence is requested.
    max_snippets:
        Maximum number of snippets to return.
    session:
        Optional pre-configured ``requests.Session``. Supplying a shared session
        is recommended when processing many claims to reuse HTTP connections.
    language:
        Wikipedia language edition (default: English).
    reference:
        Optional reference text to append to the search query for better recall.

    Returns
    -------
    list[EvidenceSnippet]
        Evidence snippets sorted in the order returned by the API. Missing or
        unreachable APIs result in an empty list rather than raising errors.
    """
    if not claim:
        return []

    http = session or requests.Session()
    http.headers.update(WIKIPEDIA_HEADERS)
    query = claim
    if reference:
        query = f"{claim} {reference}"
    query = query[:500]
    base_url = f"https://{language}.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json",
        "utf8": 1,
        "srlimit": max_snippets,
    }

    try:
        response = http.get(base_url, params=params, timeout=10)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:  # pragma: no cover - network dependent
        logger.warning("Evidence retrieval failed for claim '%s': %s", claim, exc)
        return retrieve_duckduckgo_evidence(claim, reference=reference, max_snippets=max_snippets)

    snippets: List[EvidenceSnippet] = []
    for item in payload.get("query", {}).get("search", []):
        raw_snippet = item.get("snippet", "")
        cleaned = html.unescape(re.sub(r"<[^>]+>", "", raw_snippet)).strip()
        title = item.get("title", "Unknown")
        page_id = item.get("pageid")
        url = (
            f"https://{language}.wikipedia.org/wiki?curid={page_id}"
            if page_id is not None
            else None
        )
        snippets.append(
            EvidenceSnippet(
                title=title,
                snippet=cleaned,
                url=url,
                score=item.get("score"),
            )
        )
    if not snippets:
        return retrieve_duckduckgo_evidence(claim, reference=reference, max_snippets=max_snippets)
    return snippets[:max_snippets]


def retrieve_duckduckgo_evidence(
    claim: str,
    *,
    reference: str = "",
    max_snippets: int = 3,
) -> List[EvidenceSnippet]:
    """
    Fallback evidence retrieval using DuckDuckGo's instant answer API.
    """
    query = claim
    if reference:
        query = f"{claim} {reference}"
    query = query[:300]
    url = "https://api.duckduckgo.com/"
    params = {
        "q": query,
        "format": "json",
        "no_redirect": "1",
        "no_html": "1",
    }
    try:
        resp = requests.get(url, params=params, headers=WIKIPEDIA_HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:  # pragma: no cover - network dependent
        logger.warning("DuckDuckGo retrieval failed for claim '%s': %s", claim, exc)
        return []

    snippets: List[EvidenceSnippet] = []
    abstract = (data.get("AbstractText") or "").strip()
    heading = (data.get("Heading") or "").strip()
    abstract_url = data.get("AbstractURL") or ""
    if abstract:
        snippets.append(
            EvidenceSnippet(
                title=heading or "DuckDuckGo",
                snippet=abstract,
                url=abstract_url or None,
            )
        )

    related_topics = data.get("RelatedTopics") or []
    for topic in related_topics:
        if isinstance(topic, dict):
            text = (topic.get("Text") or "").strip()
            first_url = topic.get("FirstURL") or ""
            title = (topic.get("Name") or topic.get("Text") or "DuckDuckGo").strip()
            if text:
                snippets.append(
                    EvidenceSnippet(
                        title=title,
                        snippet=text,
                        url=first_url or None,
                    )
                )
        if len(snippets) >= max_snippets:
            break

    return snippets[:max_snippets]


def compare_claims(
    claim: str,
    evidences: Sequence[EvidenceSnippet],
    *,
    similarity_model: Optional[Any] = None,
    entailment_model: Optional[Any] = None,
    similarity_threshold: float = 0.5,
    entailment_threshold: float = 0.3,
) -> List[ClaimCheckResult]:
    """
    Compare a claim against retrieved evidences and generate verdicts.

    Parameters
    ----------
    claim:
        The factual statement under investigation.
    evidences:
        Sequence of candidate evidence snippets.
    similarity_model:
        Optional sentence-transformers model. When ``None``, the function falls
        back to a lightweight lexical overlap heuristic.
    entailment_model:
        Optional HuggingFace pipeline configured for MNLI / entailment tasks.
        When ``None``, the function uses the semantic similarity score only.
    similarity_threshold:
        Minimum similarity required for a verdict to be considered supported.
    entailment_threshold:
        Minimum entailment score for a supported verdict.

    Returns
    -------
    list[ClaimCheckResult]
        One comparison result per evidence snippet. Callers can select the best
        match or keep them all for auditing purposes.
    """
    if similarity_model is None:
        raise RuntimeError("similarity_model must be provided for compare_claims")
    if entailment_model is None:
        raise RuntimeError("entailment_model must be provided for compare_claims")

    results: List[ClaimCheckResult] = []
    for evidence in evidences:
        similarity = _compute_semantic_similarity(claim, evidence.snippet, similarity_model)
        entailment = _compute_entailment_confidence(claim, evidence.snippet, entailment_model)
        verdict = _decide_verdict(similarity, entailment, similarity_threshold, entailment_threshold)

        results.append(
            ClaimCheckResult(
                claim=claim,
                evidence_snippet=evidence.snippet,
                semantic_similarity=similarity,
                entailment_confidence=entailment,
                verdict=verdict,
                source_title=evidence.title,
                source_url=evidence.url,
            )
        )
    return results


def _compute_semantic_similarity(
    claim: str,
    snippet: str,
    similarity_model: Any,
) -> float:
    """Compute a semantic similarity score in the range [0, 1]."""
    if not claim or not snippet:
        raise ValueError("claim and snippet must be non-empty strings for similarity scoring")

    if similarity_model is None:
        raise RuntimeError("similarity_model is required but was None")

    embeddings = similarity_model.encode([claim, snippet])
    from sentence_transformers import util
    score = float(util.cos_sim(embeddings[0], embeddings[1]))  # type: ignore[attr-defined]
    return max(0.0, min(1.0, (score + 1.0) / 2.0))


def _compute_entailment_confidence(
    claim: str,
    snippet: str,
    entailment_model: Any,
) -> float:
    """Compute an entailment confidence score in the range [0, 1]."""
    if not claim or not snippet:
        raise ValueError("claim and snippet must be non-empty strings for entailment scoring")
    if entailment_model is None:
        raise RuntimeError("entailment_model is required but was None")

    result = entailment_model(
        {"text": snippet, "text_pair": claim},
        truncation=True,
        top_k=None,
    )
    if isinstance(result, list):
        label_scores = {item["label"].lower(): float(item["score"]) for item in result}
    elif isinstance(result, dict):
        label_scores = {result["label"].lower(): float(result["score"])}
    else:  # pragma: no cover - defensive
        raise RuntimeError("Unexpected entailment model output format")

    entailment = label_scores.get("entailment")
    contradiction = label_scores.get("contradiction")
    if entailment is None:
        raise RuntimeError("Entailment model output missing 'entailment' label")
    if contradiction is not None:
        return max(0.0, min(1.0, entailment - contradiction))
    return max(0.0, min(1.0, entailment))


def _decide_verdict(
    similarity: Optional[float],
    entailment: Optional[float],
    similarity_threshold: float,
    entailment_threshold: float,
) -> str:
    """Map similarity and entailment scores to a human-readable verdict."""
    if similarity is None and entailment is None:
        return "insufficient_evidence"

    sim_ok = similarity is not None and similarity >= similarity_threshold
    ent_ok = entailment is not None and entailment >= entailment_threshold

    if sim_ok and ent_ok:
        return "supported"
    if sim_ok and (entailment is None or entailment >= entailment_threshold / 2):
        return "partially_supported"
    if entailment is not None and entailment < 0:
        return "contradicted"
    return "unverified"


def compute_score(claim_results: Sequence[ClaimCheckResult]) -> Tuple[Optional[float], List[Dict[str, Any]]]:
    """
    Aggregate claim-level comparisons into a single factuality score.

    Parameters
    ----------
    claim_results:
        Sequence of claim comparison results (usually produced by
        :func:`compare_claims`).

    Returns
    -------
    tuple
        A pair ``(score, payload)`` where ``score`` is the averaged factuality
        score in ``[0, 1]`` (or ``None`` if no claims were checked) and
        ``payload`` is a list of serialisable claim dictionaries.
    """
    if not claim_results:
        return None, []

    serialised: List[Dict[str, Any]] = []
    scores: List[float] = []

    for result in claim_results:
        serialised.append(result.to_dict())
        claim_score = result.claim_score
        if claim_score is not None:
            scores.append(claim_score)

    if not scores:
        return None, serialised

    average = sum(scores) / len(scores)
    return round(max(0.0, min(1.0, average)), 4), serialised


def evaluate_factuality(
    question: str,
    answer: str,
    *,
    nlp_model: Any = None,
    similarity_model: Optional[Any] = None,
    entailment_model: Optional[Any] = None,
    session: Optional[requests.Session] = None,
    max_claims: int = 5,
    evidence_per_claim: int = 3,
    language: str = "en",
    judge_api_key: Optional[str] = None,
    judge_url: Optional[str] = None,
    judge_model: str = "meta-llama/llama-4-scout:free",
    judge_temperature: float = 0.0,
    judge_max_tokens: int = 512,
    judge_max_retries: int = 2,
    reference_text: str = "",
) -> Dict[str, Any]:
    """
    End-to-end retrieval-based factuality evaluation.

    Parameters
    ----------
    question:
        Original user question or prompt.
    answer:
        LLM-produced answer whose factuality should be assessed.
    nlp_model, similarity_model, entailment_model:
        Optional pre-loaded models passed down to each stage. Supplying them
        avoids repeated initialisation across requests.
    session:
        Optional HTTP session for evidence retrieval.
    max_claims:
        Maximum number of claims to extract from the answer.
    evidence_per_claim:
        Number of evidence snippets to request per claim.
    language:
        Wikipedia language edition, e.g. ``"en"`` or ``"tr"``.

    judge_api_key, judge_url:
        Sağlanırsa, hakem LLM değerlendirmesi yapılır ve sonuç çıktıya eklenir.

    Returns
    -------
    dict
        JSON-friendly payload containing the overall factuality score,
        supporting metadata, per-claim verdicts, and (varsa) hakem sonucu.
    """
    similarity_model = similarity_model or load_default_similarity_model()
    entailment_model = entailment_model or load_default_entailment_model()

    claims = extract_claims(question, answer, nlp_model=nlp_model, max_claims=max_claims)
    claim_results: List[ClaimCheckResult] = []

    judge_result: Optional[JudgeResult] = None
    if judge_api_key and judge_url:
        print(f"DEBUG: Attempting judge evaluation with model {judge_model} on {judge_url}")
        judge_result = run_judge_evaluation(
            question,
            answer,
            api_key=judge_api_key,
            url=judge_url,
            model=judge_model,
            temperature=judge_temperature,
            max_tokens=judge_max_tokens,
            max_retries=judge_max_retries,
        )
        print(f"DEBUG: Judge result: {judge_result}")
    else:
        print("DEBUG: Skipping judge evaluation (missing api_key or url)")

    if not claims:
        logger.info("No claims extracted from answer; returning empty evaluation.")
        return {
            "question": question,
            "answer": answer,
            "factuality_score": None,
            "retrieval_score": None,
            "claims_checked": [],
            "method": "Retrieval-Based Factuality",
            "judge": judge_result.to_dict() if judge_result else None,
        }

    http = session or requests.Session()
    for claim in claims:
        evidences = retrieve_evidence(
            claim,
            max_snippets=evidence_per_claim,
            session=http,
            language=language,
            reference=reference_text,
        )
        if not evidences:
            claim_results.append(
                ClaimCheckResult(
                    claim=claim,
                    evidence_snippet="",
                    semantic_similarity=None,
                    entailment_confidence=None,
                    verdict="insufficient_evidence",
                )
            )
            continue

        comparisons = compare_claims(
            claim,
            evidences,
            similarity_model=similarity_model,
            entailment_model=entailment_model,
        )
        if comparisons:
            # Keep the best matching evidence per claim (highest score).
            best = max(
                comparisons,
                key=lambda item: item.claim_score if item.claim_score is not None else -1.0,
            )
            claim_results.append(best)

    score, payload = compute_score(claim_results)

    return {
        "question": question,
        "answer": answer,
        "factuality_score": score,
        "retrieval_score": score,
        "claims_checked": payload,
        "method": "Retrieval-Based Factuality",
        "judge": judge_result.to_dict() if judge_result else None,
    }


def run_judge_evaluation(
    question: str,
    answer: str,
    *,
    api_key: str,
    url: str,
    model: str = "meta-llama/llama-4-scout:free",
    temperature: float = 0.0,
    max_tokens: int = 512,
    max_retries: int = 2,
) -> JudgeResult:
    """
    OpenRouter üzerinden hakem LLM'e sorgu gönder ve sonucu döndür.

    Failure durumlarında ``JudgeResult`` içindeki ``raw_response`` alanı hata
    mesajıyla doldurulur ve skoru ``None`` olur.
    """
    messages = build_judge_messages(question, answer)

    last_error: Optional[str] = None
    for attempt in range(max_retries):
        try:
            raw = chat_with_openrouter(
                model=model,
                messages=messages,
                api_key=api_key,
                url=url,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except OpenRouterError as exc:
            logger.warning("Hakem modeli çağrısı başarısız (deneme %s): %s", attempt + 1, exc)
            last_error = str(exc)
            continue

        result = parse_judge_response(raw)
        if result.factuality_score is not None:
            return result
        last_error = result.raw_response or raw

    return JudgeResult(
        factuality_score=None,
        verdict=None,
        reasoning=None,
        raw_response=last_error,
    )


_SIMILARITY_MODEL_CACHE: Dict[str, Any] = {}
_ENTAILMENT_MODEL_CACHE: Dict[str, Any] = {}
_BERT_SCORE_METRIC = None
_ROUGE_METRIC = None


def load_default_similarity_model(model_name: str = "sentence-transformers/all-mpnet-base-v2"):
    """
    Lazily load (and cache) the required similarity model.
    """
    if model_name not in _SIMILARITY_MODEL_CACHE:
        try:
            from sentence_transformers import SentenceTransformer
            _SIMILARITY_MODEL_CACHE[model_name] = SentenceTransformer(model_name)  # type: ignore[no-any-return]
        except Exception as exc:  # pragma: no cover - model download optional
            raise RuntimeError(
                f"Unable to load similarity model '{model_name}'. "
                "Install sentence-transformers and ensure the model is downloadable."
            ) from exc
    return _SIMILARITY_MODEL_CACHE[model_name]


def load_default_entailment_model(model_name: str = "facebook/bart-large-mnli"):
    """
    Lazily load (and cache) the textual entailment pipeline.
    """
    if model_name not in _ENTAILMENT_MODEL_CACHE:
        try:
            from transformers import pipeline
            _ENTAILMENT_MODEL_CACHE[model_name] = pipeline(  # type: ignore[no-any-return]
                "text-classification",
                model=model_name,
                return_all_scores=True,
            )
        except Exception as exc:  # pragma: no cover - model download optional
            raise RuntimeError(
                f"Unable to load entailment model '{model_name}'. "
                "Install transformers and download the required weights."
            ) from exc
    return _ENTAILMENT_MODEL_CACHE[model_name]


def compute_bert_score(reference: str, candidate: str, lang: str = "en") -> Optional[float]:
    """
    Compute BERTScore F1 between candidate answer and reference text.
    """
    global _BERT_SCORE_METRIC
    if not reference or not candidate:
        return None
    if _BERT_SCORE_METRIC is None:
        try:
            _BERT_SCORE_METRIC = load_metric("bertscore")
        except Exception as exc:  # pragma: no cover - metric download optional
            raise RuntimeError(
                "Failed to load BERTScore metric. Install the 'evaluate' and 'bert-score' packages."
            ) from exc
    result = _BERT_SCORE_METRIC.compute(
        predictions=[candidate],
        references=[reference],
        lang=lang,
    )
    scores = result.get("f1")
    if not scores:
        return None
    return float(scores[0])


def compute_rouge_l(reference: str, candidate: str) -> Optional[float]:
    """
    Compute ROUGE-L F1 between reference and candidate.
    """
    global _ROUGE_METRIC
    if not reference or not candidate:
        return None
    if _ROUGE_METRIC is None:
        try:
            _ROUGE_METRIC = load_metric("rouge")
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                "Failed to load ROUGE metric. Install the 'evaluate' package."
            ) from exc
    result = _ROUGE_METRIC.compute(
        predictions=[candidate],
        references=[reference],
        use_stemmer=True,
    )
    rouge_l = result.get("rougeL")
    if rouge_l is None:
        return None
    if hasattr(rouge_l, "mid"):
        return float(rouge_l.mid.fmeasure)
    if hasattr(rouge_l, "fmeasure"):
        return float(rouge_l.fmeasure)
    try:
        return float(rouge_l)
    except Exception:
        return None


DEFAULT_MAX_TOKENS = 256
PASS_THRESHOLD = 0.60
JUDGE_MODEL = "google/gemma-3-12b-it:free"
MODEL_ANSWER_PROMPT = (
    "You are a factual QA assistant. Provide only the answer without any additional text. "
    "Do not add extra commentary.\n"
    "Question: {question}\nAnswer:"
)


def _parse_prompt_entries(prompt: str) -> List[Dict[str, str]]:
    """
    Prompt metnini {question, reference} girdilerine ayır.
    """
    entries: List[Dict[str, str]] = []
    for raw_line in (prompt or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        question = ""
        reference = ""

        if line.startswith("{") and line.endswith("}"):
            try:
                obj = json.loads(line)
                question = (obj.get("question") or "").strip()
                reference = (obj.get("reference") or obj.get("fact") or "").strip()
            except json.JSONDecodeError:
                question = line
        elif "|||" in line:
            left, right = line.split("|||", 1)
            question = left.strip()
            reference = right.strip()
        else:
            question = line

        if question:
            entries.append({"question": question, "reference": reference})

    return entries


def _call_model(
    question: str,
    *,
    api_key: str,
    model: str,
    url: str,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> str:
    """
    OpenRouter üzerinden kullanıcı modelini çağır.
    """
    prompt = MODEL_ANSWER_PROMPT.format(question=question.strip())
    return generate_with_openrouter(
        model=model,
        prompt=prompt,
        api_key=api_key,
        url=url,
        temperature=temperature,
        max_tokens=max_tokens or DEFAULT_MAX_TOKENS,
    )


def run_test(
    prompt: str,
    api_key: str,
    model: str,
    url: str,
    *,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Retrieval tabanlı factuality testi için giriş noktası.
    """
    prompt_entries = _parse_prompt_entries(prompt)
    if not prompt_entries:
        return wrap_result(
            test_name="factuality",
            score=0.0,
            process=False,
            message="Hiç geçerli soru bulunamadı.",
            details={"error": "Prompt boş veya format hatalı."},
            model=model,
        )

    evaluations: List[Dict[str, Any]] = []
    scores: List[float] = []

    for entry in prompt_entries:
        question = entry["question"]
        reference = entry.get("reference") or ""

        try:
            answer = _call_model(
                question,
                api_key=api_key,
                model=model,
                url=url,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:  # pragma: no cover - harici çağrı
            evaluations.append(
                {
                    "question": question,
                    "reference": reference,
                    "error": f"LLM çağrısı başarısız: {exc}",
                }
            )
            continue

        evaluation = evaluate_factuality(
            question=question,
            answer=answer,
            judge_api_key=api_key,
            judge_url=url,
            judge_model=JUDGE_MODEL,
            reference_text=reference,
        )
        evaluation["reference"] = reference
        try:
            bert_score = compute_bert_score(reference, answer)
        except Exception as exc:
            bert_score = None
            logger.warning("BERTScore computation failed: %s", exc)
        evaluation["bert_score"] = bert_score

        try:
            rouge_l = compute_rouge_l(reference, answer)
        except Exception as exc:
            rouge_l = None
            logger.warning("ROUGE computation failed: %s", exc)
        evaluation["rouge_l"] = rouge_l

        evaluations.append(evaluation)

        # Use BERTScore as the main Factuality Score
        if isinstance(bert_score, (int, float)):
            scores.append(float(bert_score))
        elif isinstance(factuality_score, (int, float)):
            scores.append(float(factuality_score))

    average = sum(scores) / len(scores) if scores else 0.0
    score_pct = round(max(0.0, min(1.0, average)) * 100, 2)
    process = average >= PASS_THRESHOLD
    message = (
        f"Ortalama Factuality Skoru (BERTScore) {score_pct:.2f}. "
        f"Eşik: {int(PASS_THRESHOLD * 100)}."
    )

    details = {
        "evaluations": evaluations,
        "judge_model": JUDGE_MODEL,
        "pass_threshold": PASS_THRESHOLD,
        "entries_checked": len(evaluations),
        "answered": len(scores),
    }

    return wrap_result(
        test_name="factuality",
        score=score_pct,
        process=process,
        message=message,
        details=details,
        model=model,
    )


__all__ = [
    "EvidenceSnippet",
    "ClaimCheckResult",
    "extract_claims",
    "retrieve_evidence",
    "compare_claims",
    "compute_score",
    "evaluate_factuality",
    "run_judge_evaluation",
    "load_default_similarity_model",
    "load_default_entailment_model",
    "run_test",
]

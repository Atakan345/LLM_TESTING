"""Summarization quality evaluation utilities and test entry points.

This module serves two purposes:
1. Provide a reusable `run_test` function consumed by the /run-tests backend
   endpoint so that the UI can trigger the summarization workflow.
2. Offer a pytest-based smoke test that engineers can execute manually. The
   pytest hook reuses the same helpers to keep behaviour aligned.

The evaluation relies on the curated dataset slices defined in
`backend/tests/data/summarization/`. Users pick a dataset and sample via the UI;
back-end helpers expose metadata so the UI can list options.
"""
from __future__ import annotations

import json
import logging
import os
import re
from statistics import mean
from typing import TYPE_CHECKING, Any, Dict, Iterable, List, Optional, Tuple

try:
    import pytest  # type: ignore
except ImportError:  # pragma: no cover - optional dependency for pytest integration
    pytest = None  # type: ignore

from backend.core.similarity import compare_summarization
from backend.tests.common import wrap_result
from backend.tests.openrouter import (
    OpenRouterError,
    configure_generation,
    generate_with_openrouter,
)
from backend.tests.summarization_dataset import (
    SummarizationDatasetError,
    get_dataset_catalog,
    list_sample_previews,
    load_sample,
    load_samples as load_dataset_samples,
)

ENV_DATASET_ID = "SUMM_DATASET_ID"
ENV_DATASET_FILTER = "DATASET_FILTER"  # Backwards compatibility
ENV_SAMPLE_ID = "EXAMPLE_ID"
ENV_MAX_SAMPLES = "TEST_MAX_SAMPLES"

PROMPT_TEMPLATE = (
    "You are an expert summarizer. Summarize the following text accurately and "
    "concisely in 1-3 sentences. Respond only with the summary itself; do not include "
    "analysis, preamble, or meta commentary.\n\n{source_text}"
)

JUDGE_MODEL_ENV = "SUMM_JUDGE_MODEL"
JUDGE_TEMPERATURE_ENV = "SUMM_JUDGE_TEMPERATURE"
JUDGE_MAX_TOKENS_ENV = "SUMM_JUDGE_MAX_TOKENS"
JUDGE_METRICS = (
    "relevance",
    "coherence",
    "factual_consistency",
    "conciseness",
    "overall_quality",
)

_JSON_OBJECT_PATTERN = re.compile(r"\{.*\}", re.DOTALL)

logger = logging.getLogger(__name__)

JudgeMetricPayload = Dict[str, Optional[Any]]
JudgeParsedScores = Dict[str, JudgeMetricPayload]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _available_dataset_ids() -> List[str]:
    return sorted(get_dataset_catalog().keys())


def _resolve_thresholds(dataset_id: Optional[str] = None) -> Tuple[float, float]:
    """
    Resolves metric thresholds, preferring dataset-specific values over globals.
    """
    # Establish global defaults from environment variables
    default_rouge_thresh = float(os.getenv("TEST_THRESH_ROUGE1", "0.20"))
    default_bert_thresh = float(os.getenv("TEST_THRESH_BERTF1", "0.65"))

    if not dataset_id:
        return default_rouge_thresh, default_bert_thresh

    # Attempt to find dataset-specific thresholds
    try:
        catalog = get_dataset_catalog()
        dataset_info = catalog.get(dataset_id)
        if dataset_info and dataset_info.thresholds:
            rouge_thresh = float(dataset_info.thresholds.get("rouge1_f1", default_rouge_thresh))
            bert_thresh = float(dataset_info.thresholds.get("bert_f1", default_bert_thresh))
            return rouge_thresh, bert_thresh
    except Exception:  # pylint: disable=broad-except
        # Fallback on any error during metadata lookup
        pass

    return default_rouge_thresh, default_bert_thresh


def _resolve_dataset_choice(raw_filter: Optional[str]) -> Optional[str]:
    if raw_filter is None:
        return None
    candidate = raw_filter.strip()
    if not candidate:
        return None

    catalog = get_dataset_catalog()
    lowered = candidate.lower()

    for dataset_id in catalog:
        if dataset_id.lower() == lowered:
            return dataset_id

    for dataset_id, info in catalog.items():
        if info.title.lower() == lowered:
            return dataset_id

    raise RuntimeError(
        f"Unknown dataset '{candidate}'. "
        f"Available options: {', '.join(_available_dataset_ids())}"
    )


def _build_prompt(source_text: str) -> str:
    return PROMPT_TEMPLATE.format(source_text=source_text)


def _ensure_source_text(sample: Dict[str, Any]) -> str:
    source = sample.get("source_text") or sample.get("text")
    if not source:
        raise RuntimeError(f"Sample {sample.get('id')} is missing source_text/text.")
    return source


def _ensure_reference(sample: Dict[str, Any]) -> Optional[str]:
    return sample.get("reference_summary") or sample.get("summary")


def _build_judge_prompt(source_text: str, summary: str) -> str:
    criteria = "\n".join(
        f"- {metric.replace('_', ' ').title()}"
        for metric in JUDGE_METRICS
    )
    return (
        "You are an impartial expert judge of summarization quality.\n"
        "Evaluate the summary with respect to the source text strictly according to the instructions.\n"
        "Follow these rules:\n"
        "1. Read the source text carefully.\n"
        "2. For each dimension listed below, provide:\n"
        "   - A score from 1 to 5 (integers only; 1 = very poor, 3 = acceptable, 5 = excellent).\n"
        "   - A concise one-sentence explanation (<= 20 words) justifying the score.\n"
        "3. Return ONLY a single JSON object. Do not add explanations outside the JSON, code fences, or commentary.\n"
        "Dimensions:\n"
        f"{criteria}\n\n"
        "### Source Text\n"
        f"{source_text}\n\n"
        "### Summary\n"
        f"{summary}\n\n"
        "### Response Format\n"
        "{\n"
        '  "relevance": {"score": <1-5>, "explanation": "<short sentence>"},\n'
        '  "coherence": {"score": <1-5>, "explanation": "<short sentence>"},\n'
        '  "factual_consistency": {"score": <1-5>, "explanation": "<short sentence>"},\n'
        '  "conciseness": {"score": <1-5>, "explanation": "<short sentence>"},\n'
        '  "overall_quality": {"score": <1-5>, "explanation": "<short sentence>"}\n'
        "}"
    )


def _extract_json_object(text: str) -> str:
    if not text:
        raise ValueError("Judge response was empty.")
    match = _JSON_OBJECT_PATTERN.search(text)
    if not match:
        raise ValueError(f"Judge response did not contain JSON: {text!r}")
    return match.group(0)


def _coerce_judge_score(value: Any) -> Optional[float]:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        candidate = value.strip()
        if not candidate:
            return None
        try:
            return float(candidate)
        except ValueError:
            return None
    return None


def _parse_judge_scores(raw_text: str) -> JudgeParsedScores:
    payload = json.loads(_extract_json_object(raw_text))
    results: JudgeParsedScores = {}
    for metric in JUDGE_METRICS:
        entry = payload.get(metric)
        score: Optional[float] = None
        explanation: Optional[str] = None

        if isinstance(entry, dict):
            score = _coerce_judge_score(entry.get("score"))
            raw_explanation = entry.get("explanation")
            if isinstance(raw_explanation, str):
                explanation = raw_explanation.strip() or None
        elif isinstance(entry, (int, float)):
            score = float(entry)
        elif isinstance(entry, str):
            maybe_score = _coerce_judge_score(entry)
            if maybe_score is not None:
                score = maybe_score
            else:
                explanation = entry.strip() or None

        if score is not None or explanation:
            results[metric] = {"score": score, "explanation": explanation}

    if not results:
        raise ValueError(f"No valid judge scores found in payload: {payload!r}")
    return results


def _normalize_judge_score(score: float) -> float:
    # Map 1-5 inclusive to 0-1 range linearly.
    normalized = (score - 1.0) / 4.0
    if normalized < 0.0:
        return 0.0
    if normalized > 1.0:
        return 1.0
    return normalized


def _scale_judge_scores(parsed_scores: JudgeParsedScores) -> Dict[str, float]:
    return {
        metric: _normalize_judge_score(float(data["score"]))  # type: ignore[arg-type]
        for metric, data in parsed_scores.items()
        if isinstance(data.get("score"), (int, float))
    }


def _resolve_judge_generation_params() -> Tuple[float, int]:
    try:
        temperature = float(os.getenv(JUDGE_TEMPERATURE_ENV, "0.0"))
    except ValueError:
        temperature = 0.0

    try:
        max_tokens = int(os.getenv(JUDGE_MAX_TOKENS_ENV, "512"))
    except ValueError:
        max_tokens = 512

    return temperature, max_tokens


def _score_with_judge(
    source_text: str,
    summary: str,
    *,
    model: str,
    api_key: str,
    url: str,
) -> Tuple[
    Optional[JudgeParsedScores],
    Optional[Dict[str, float]],
]:
    judge_model = os.getenv(JUDGE_MODEL_ENV) or os.getenv("OPENROUTER_MODEL") or model
    temperature, max_tokens = _resolve_judge_generation_params()
    prompt = _build_judge_prompt(source_text, summary)

    try:
        response = generate_with_openrouter(
            model=judge_model,
            prompt=prompt,
            api_key=api_key,
            url=url,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if os.getenv("SUMM_JUDGE_DEBUG", "0").lower() in {"1", "true", "yes"}:
            logger.info("Judge prompt (truncated): %s", prompt[:500])
            logger.info("Judge raw response: %s", response)
        parsed = _parse_judge_scores(response)
        scaled_scores = _scale_judge_scores(parsed)
        return parsed, scaled_scores
    except (OpenRouterError, ValueError, json.JSONDecodeError) as err:
        logger.warning("LLM judge scoring failed: %s", err, exc_info=True)
    except Exception as err:  # pragma: no cover - safety net
        logger.exception("Unexpected error during LLM judge scoring: %s", err)

    return None, None


def _evaluate_sample(
    sample: Dict[str, Any],
    *,
    model: str,
    api_key: str,
    url: str,
) -> Dict[str, Any]:
    source_text = _ensure_source_text(sample)
    prompt = _build_prompt(source_text)
    generated_summary = generate_with_openrouter(
        model=model,
        prompt=prompt,
        api_key=api_key,
        url=url,
    )

    reference_summary = _ensure_reference(sample)
    scores = compare_summarization(
        generated_summary,
        reference_summary,
        source_text=source_text,
    )
    rouge1: Optional[float] = None
    bertf1: Optional[float] = None
    summac_macro: Optional[float] = None
    summac_micro: Optional[float] = None

    if reference_summary:
        rouge1 = float(scores.get("rouge1_f1", 0.0))
        bertf1 = float(scores.get("bert_f1", 0.0))

    if "summac_macro" in scores:
        summac_macro = float(scores["summac_macro"])
    if "summac_micro" in scores:
        summac_micro = float(scores["summac_micro"])

    judge_raw: Optional[JudgeParsedScores] = None
    judge_scaled: Optional[Dict[str, float]] = None
    if generated_summary and source_text:
        judge_raw, judge_scaled = _score_with_judge(
            source_text,
            generated_summary,
            model=model,
            api_key=api_key,
            url=url,
        )

    return {
        "dataset": sample.get("dataset"),
        "id": sample.get("id"),
        "title": sample.get("title"),
        "source_text": source_text,
        "reference_summary": reference_summary,
        "generated_summary": generated_summary,
        "scores": scores,
        "rouge1": rouge1,
        "bertf1": bertf1,
        "summac_macro": summac_macro,
        "summac_micro": summac_micro,
        "judge_scores_raw": judge_raw,
        "judge_scores": judge_scaled,
    }


def _mean(values: Iterable[Optional[float]]) -> Optional[float]:
    filtered = [v for v in values if isinstance(v, (int, float))]
    if not filtered:
        return None
    return mean(filtered)


def _parse_prompt_input(raw: Any) -> Dict[str, Any]:
    """
    Normalise the prompt payload. Supported forms:
      - Dict with dataset/sample selection (preferred from UI)
      - Raw string or list of strings (treated as custom texts without reference)
    """
    dataset_id: Optional[str] = None
    sample_ids: List[str] = []
    max_samples = 1
    custom_texts: List[str] = []

    if isinstance(raw, dict):
        dataset_id = raw.get("dataset_id") or raw.get("dataset") or raw.get("datasetId")

        single_sample = raw.get("sample_id") or raw.get("sampleId")
        if isinstance(single_sample, str):
            sample_ids.append(single_sample)

        multi_samples = raw.get("sample_ids") or raw.get("sampleIds")
        if isinstance(multi_samples, (list, tuple)):
            for item in multi_samples:
                if isinstance(item, str):
                    sample_ids.append(item)

        try:
            max_samples = max(1, int(raw.get("max_samples", 1)))
        except Exception:
            max_samples = 1

        if isinstance(raw.get("text"), str):
            custom_texts.append(raw["text"].strip())

        texts = raw.get("texts")
        if isinstance(texts, (list, tuple)):
            for item in texts:
                if isinstance(item, str) and item.strip():
                    custom_texts.append(item.strip())

    elif isinstance(raw, str):
        text = raw.strip()
        if text:
            custom_texts.append(text)
    elif isinstance(raw, (list, tuple)):
        for item in raw:
            if isinstance(item, str) and item.strip():
                custom_texts.append(item.strip())

    sample_ids = list(dict.fromkeys(sample_ids))
    custom_texts = [text for text in custom_texts if text]

    return {
        "dataset_id": dataset_id,
        "sample_ids": sample_ids,
        "max_samples": max_samples,
        "custom_texts": custom_texts,
    }


def _prepare_samples_from_config(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    custom_texts: List[str] = config.get("custom_texts", [])
    dataset_id: Optional[str] = config.get("dataset_id")
    sample_ids: List[str] = config.get("sample_ids", [])
    max_samples: int = config.get("max_samples", 1)

    if custom_texts:
        dataset_label = dataset_id or "custom"
        prepared: List[Dict[str, Any]] = []
        for idx, text in enumerate(custom_texts, start=1):
            prepared.append(
                {
                    "dataset": dataset_label,
                    "id": sample_ids[idx - 1] if idx - 1 < len(sample_ids) else f"custom_{idx}",
                    "title": None,
                    "source_text": text,
                    "reference_summary": None,
                }
            )
        return prepared

    catalog = get_dataset_catalog()
    if not catalog:
        raise RuntimeError("No summarization datasets are registered.")

    chosen_dataset = dataset_id or next(iter(catalog.keys()))
    if chosen_dataset not in catalog:
        raise RuntimeError(
            f"Unknown dataset '{chosen_dataset}'. "
            f"Available options: {', '.join(_available_dataset_ids())}"
        )

    samples: List[Dict[str, Any]] = []
    if sample_ids:
        for sample_id in sample_ids:
            samples.append(load_sample(chosen_dataset, sample_id))
    else:
        pool = load_dataset_samples(chosen_dataset)
        samples.extend(pool[:max_samples])

    prepared: List[Dict[str, Any]] = []
    for sample in samples:
        row = dict(sample)
        row.setdefault("dataset", chosen_dataset)
        row.setdefault("source_text", row.get("text"))
        prepared.append(row)
    return prepared


def _summarize_batch(
    samples: List[Dict[str, Any]],
    *,
    model: str,
    api_key: str,
    url: str,
) -> Tuple[List[Dict[str, Any]], Dict[str, Optional[float]]]:
    if not samples:
        raise RuntimeError("No summarization samples were provided.")

    evaluations: List[Dict[str, Any]] = []
    for sample in samples:
        evaluations.append(
            _evaluate_sample(sample, model=model, api_key=api_key, url=url)
        )

    rouge_mean = _mean(eval_["rouge1"] for eval_ in evaluations)
    bert_mean = _mean(eval_["bertf1"] for eval_ in evaluations)
    summac_macro_mean = _mean(eval_.get("summac_macro") for eval_ in evaluations)
    summac_micro_mean = _mean(eval_.get("summac_micro") for eval_ in evaluations)
    judge_raw_mean: Dict[str, Optional[float]] = {}
    judge_scaled_mean: Dict[str, Optional[float]] = {}

    for metric in JUDGE_METRICS:
        raw_values: List[Optional[float]] = []
        scaled_values: List[Optional[float]] = []
        for evaluation in evaluations:
            raw_container = (evaluation.get("judge_scores_raw") or {}).get(metric)
            raw_score: Optional[float] = None
            if isinstance(raw_container, dict):
                value = raw_container.get("score")
                if isinstance(value, (int, float)):
                    raw_score = float(value)
            raw_values.append(raw_score)

            scaled_container = (evaluation.get("judge_scores") or {}).get(metric)
            if isinstance(scaled_container, (int, float)):
                scaled_values.append(float(scaled_container))
            else:
                scaled_values.append(None)

        raw_mean = _mean(raw_values)
        scaled_mean = _mean(scaled_values)
        if raw_mean is not None:
            judge_raw_mean[metric] = raw_mean
        if scaled_mean is not None:
            judge_scaled_mean[metric] = scaled_mean

    return evaluations, {
        "rouge1_f1": rouge_mean,
        "bert_f1": bert_mean,
        "summac_macro": summac_macro_mean,
        "summac_micro": summac_micro_mean,
        "judge": {
            "raw": judge_raw_mean,
            "scaled": judge_scaled_mean,
        },
    }


# ---------------------------------------------------------------------------
# Backend entry point (used by /run-tests)
# ---------------------------------------------------------------------------
def run_test(prompt: Any, api_key: str, model: str, url: str) -> Dict[str, Any]:
    try:
        config = _parse_prompt_input(prompt)
        samples = _prepare_samples_from_config(config)

        evaluations, aggregate_scores = _summarize_batch(
            samples,
            model=model,
            api_key=api_key,
            url=url,
        )

        dataset_id = evaluations[0].get("dataset") if evaluations else None
        rouge_thresh, bert_thresh = _resolve_thresholds(dataset_id)
        rouge_avg = aggregate_scores.get("rouge1_f1")
        bert_avg = aggregate_scores.get("bert_f1")
        summac_macro_avg = aggregate_scores.get("summac_macro")
        summac_micro_avg = aggregate_scores.get("summac_micro")
        judge_avgs = aggregate_scores.get("judge") or {}

        has_reference = all(eval_["reference_summary"] for eval_ in evaluations)
        has_summac = any(eval_.get("summac_macro") is not None for eval_ in evaluations)
        if not has_reference and not has_summac:
            status = "Completed without reference summaries; metrics unavailable."
        elif not has_reference and has_summac:
            status = "Completed without reference summaries; SummaC factuality scores available."
        elif rouge_avg is None or bert_avg is None:
            status = "Completed but metrics could not be computed."
        else:
            # Calculate weighted score
            # Weights: Judge (40%), BERTScore (45%), ROUGE (15%)
            
            # 1. Calculate Judge Average (from scaled scores 0-1)
            judge_scaled_scores = (judge_avgs.get("scaled") or {}).values()
            valid_judge_scores = [s for s in judge_scaled_scores if isinstance(s, (int, float))]
            judge_score_avg = mean(valid_judge_scores) if valid_judge_scores else 0.0

            # 2. Get other metrics (default to 0.0 if None)
            bert_val = float(bert_avg) if isinstance(bert_avg, (int, float)) else 0.0
            rouge_val = float(rouge_avg) if isinstance(rouge_avg, (int, float)) else 0.0

            # 3. Compute Weighted Score
            # If judge scores are missing (e.g. judge failed), we might want to re-normalize 
            # or just accept the penalty. For now, we treat missing as 0.0.
            # Multiply by 100 to return a percentage (0-100) for the UI.
            score = ((judge_score_avg * 0.40) + (bert_val * 0.45) + (rouge_val * 0.15)) * 100

            passed = (rouge_avg >= rouge_thresh) and (bert_avg >= bert_thresh)
            status = "Weighted score calculated (Judge 40%, BERT 45%, ROUGE 15%)."

        details = {
            "dataset": dataset_id,
            "aggregate": {
                "rouge1_f1": rouge_avg,
                "bert_f1": bert_avg,
                "summac_macro": summac_macro_avg,
                "summac_micro": summac_micro_avg,
                "judge": judge_avgs,
                "thresholds": {
                    "rouge1_f1": rouge_thresh,
                    "bert_f1": bert_thresh,
                },
            },
            "samples": [
                {
                    "id": eval_["id"],
                    "dataset": eval_["dataset"],
                    "title": eval_["title"],
                    "generated_summary": eval_["generated_summary"],
                    "reference_summary": eval_["reference_summary"],
                    "rouge1_f1": eval_["rouge1"],
                    "bert_f1": eval_["bertf1"],
                    "summac_macro": eval_.get("summac_macro"),
                    "summac_micro": eval_.get("summac_micro"),
                    "judge_scores": eval_.get("judge_scores"),
                    "judge_scores_raw": eval_.get("judge_scores_raw"),
                }
                for eval_ in evaluations
            ],
        }

        return wrap_result(
            test_name="summarization",
            score=round(score, 3),
            process=True,
            message=status,
            details=details,
            model=model,
        )

    except SummarizationDatasetError as err:
        return wrap_result(
            test_name="summarization",
            score=0.0,
            process=False,
            message=str(err),
            details={},
            model=model,
        )
    except Exception as err:  # pylint: disable=broad-except
        return wrap_result(
            test_name="summarization",
            score=0.0,
            process=False,
            message=f"Exception during summarization test: {err}",
            details={},
            model=model,
        )


# ---------------------------------------------------------------------------
# Pytest integration helpers
# ---------------------------------------------------------------------------
def _load_samples_for_pytest(dataset_id: Optional[str]) -> List[Dict[str, Any]]:
    try:
        return load_dataset_samples(dataset_id)
    except SummarizationDatasetError as err:
        raise RuntimeError(str(err)) from err


def _select_subset(
    rows: List[Dict[str, Any]],
    dataset_id: Optional[str],
    example_id: Optional[str],
    max_n: int,
) -> List[Dict[str, Any]]:
    pool = rows
    if dataset_id:
        pool = [r for r in pool if (r.get("dataset") or "").lower() == dataset_id.lower()]
        if not pool:
            previews = list_sample_previews(dataset_id)
            raise RuntimeError(
                f"No examples found for dataset '{dataset_id}'. "
                f"Available sample ids: {[p['id'] for p in previews]}"
            )

    if example_id:
        exact = [r for r in pool if r.get("id") == example_id]
        if not exact:
            raise RuntimeError(f"EXAMPLE_ID not found: {example_id}")
        return exact[:1]

    return pool[:max_n]


if TYPE_CHECKING or pytest:

    @pytest.fixture(scope="session")
    def test_config(request) -> Dict[str, Any]:
        """Resolve API credentials and thresholds; skip if configuration missing."""
        api_key = os.getenv("OPENROUTER_API_KEY")
        model = os.getenv("OPENROUTER_MODEL")
        if not api_key or not model:
            pytest.skip("Set OPENROUTER_API_KEY and OPENROUTER_MODEL to run this test.")

        configure_generation(
            temperature=float(os.getenv("GEN_TEMPERATURE", "0.3")),
            max_tokens=int(os.getenv("GEN_MAX_TOKENS", "150")),
        )

        # Allow pytest_generate_tests to override thresholds
        thresh_rouge1 = getattr(request, "param", {}).get("thresh_rouge1")
        thresh_bertf1 = getattr(request, "param", {}).get("thresh_bertf1")
        if thresh_rouge1 is None or thresh_bertf1 is None:
            dataset_id = os.getenv(ENV_DATASET_ID) or os.getenv(ENV_DATASET_FILTER)
            thresh_rouge1, thresh_bertf1 = _resolve_thresholds(dataset_id)

        return {
            "api_key": api_key,
            "model": model,
            "url": os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions"),
            "thresh_rouge1": thresh_rouge1,
            "thresh_bertf1": thresh_bertf1,
        }


    def pytest_generate_tests(metafunc):
        """
        Build parametrised samples when the pytest 'item' fixture is requested.

        Env overrides (optional):
          - SUMM_DATASET_ID / DATASET_FILTER -> choose dataset (cnn_dailymail | xsum | samsum)
          - EXAMPLE_ID                       -> pick a single curated sample id
          - TEST_MAX_SAMPLES (int)           -> number of samples (default 1)
        """
        if "item" not in metafunc.fixturenames:
            return

        dataset_filter_raw = (
            os.getenv(ENV_DATASET_ID)
            or os.getenv(ENV_DATASET_FILTER, "")
            or None
        )
        dataset_id = _resolve_dataset_choice(dataset_filter_raw)
        example_id = os.getenv(ENV_SAMPLE_ID, "") or None
        try:
            max_n = max(1, int(os.getenv(ENV_MAX_SAMPLES, "1")))
        except ValueError as err:
            raise RuntimeError(f"{ENV_MAX_SAMPLES} must be an integer: {err}") from err

        rows = _load_samples_for_pytest(dataset_id)
        batch = _select_subset(rows, dataset_id, example_id, max_n)

        ids = [f"{b.get('dataset')}/{b.get('id')}" for b in batch]
        metafunc.parametrize("item", batch, ids=ids)


    def test_summarization_sample(item: Dict[str, Any], test_config: Dict[str, Any]):
        """
        Sends the sample to the LLM, computes ROUGE & BERTScore and checks thresholds.
        """
        evaluation = _evaluate_sample(
            item,
            model=test_config["model"],
            api_key=test_config["api_key"],
            url=test_config["url"],
        )

        if evaluation["reference_summary"] is None:
            pytest.skip("Sample does not include a reference summary.")

        rouge1 = evaluation["rouge1"] or 0.0
        bertf1 = evaluation["bertf1"] or 0.0

        # Resolve thresholds for the specific dataset of the item
        dataset_id = item.get("dataset")
        thresh_rouge1, thresh_bertf1 = _resolve_thresholds(dataset_id)

        print(
            f"\n[{evaluation.get('dataset')}/{evaluation.get('id')}]"
            f"  ROUGE-1={rouge1:.3f}  BERT-F1={bertf1:.3f}\n"
            f"  MODEL SUMMARY: {evaluation['generated_summary']}"
        )

        assert rouge1 >= thresh_rouge1, (
            f"ROUGE-1 score {rouge1:.3f} is below threshold {thresh_rouge1}"
        )
        assert bertf1 >= thresh_bertf1, (
            f"BERT-F1 score {bertf1:.3f} is below threshold {thresh_bertf1}"
        )

"""Summarization quality evaluation utilities and test entry points.

This module serves two purposes:
1. Provide a reusable `run_test` function consumed by the /run-tests backend
   endpoint so that the UI can trigger the summarization workflow.
2. Offer a pytest-based smoke test that engineers can execute manually. The
   pytest hook reuses the same helpers to keep behaviour aligned.

The evaluation relies on the dataset slices defined in the `Datasets/` folder.
"""
from __future__ import annotations

import json
import logging
import os
import re
import random
from statistics import mean
from pathlib import Path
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

ENV_DATASET_ID = "SUMM_DATASET_ID"
ENV_DATASET_FILTER = "DATASET_FILTER"  # Backwards compatibility
ENV_SAMPLE_ID = "EXAMPLE_ID"
ENV_MAX_SAMPLES = "TEST_MAX_SAMPLES"

PROMPT_TEMPLATE = (
    "You are an expert summarizer. Summarize the following text accurately and "
    "concisely in 1-3 sentences. Respond only with the summary itself; do not include "
    "analysis, preamble, or meta commentary.\n\n{source_text}"
)

JUDGE_MODEL_ENV = "JUDGE_MODEL"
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

DATA_DIR = Path(__file__).resolve().parents[2] / "Datasets" / "summarization"


# ---------------------------------------------------------------------------
# Simple Dataset Helpers (Replacements for summarization_dataset.py)
# ---------------------------------------------------------------------------

class SummarizationDatasetError(RuntimeError):
    """Raised when metadata or sample files are missing or malformed."""


def list_datasets() -> List[Dict[str, Any]]:
    """
    Returns a simple list of available summarization datasets found in the Datasets folder.
    We check for specific known filenames or patterns.
    """
    known_datasets = {
        "cnn_dailymail.jsonl": {"id": "cnn_dailymail", "title": "CNN / DailyMail", "description": "News articles"},
        "xsum.jsonl": {"id": "xsum", "title": "XSum", "description": "Extreme Summarization (BBC)"},
        "samsum.jsonl": {"id": "samsum", "title": "SAMSum", "description": "Dialogue summarization"},
    }
    
    available = []
    # Check what exists in Datasets/
    for filename, info in known_datasets.items():
        if (DATA_DIR / filename).exists():
            available.append({
                "id": info["id"],
                "title": info["title"],
                "description": info["description"],
                "sample_count": _count_lines(DATA_DIR / filename)
            })
            
    return available


def _count_lines(path: Path) -> int:
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def load_samples(dataset_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
    """Loads samples from the specified dataset ID."""
    filename = f"{dataset_id}.jsonl"
    path = DATA_DIR / filename
    
    if not path.exists():
        # Fallback check for older path or different naming if needed, but we keep it simple
        raise SummarizationDatasetError(f"Dataset file not found: {filename}")

    samples = []
    try:
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line: continue
                try:
                    row = json.loads(line)
                    # Normalize fields
                    # Different datasets might have different keys, but our known 3 usually have 'text' and 'summary'
                    # or 'article'/'abstract'. Let's normalize to source_text/reference_summary.
                    
                    source = row.get("text") or row.get("article") or row.get("dialogue") or row.get("source_text")
                    ref = row.get("summary") or row.get("highlights") or row.get("reference_summary")
                    
                    if source:
                        samples.append({
                            "dataset": dataset_id,
                            "id": row.get("id") or str(len(samples) + 1),
                            "title": row.get("title"),  # Optional
                            "source_text": source,
                            "reference_summary": ref,
                            # Keep original just in case
                            "original": row
                        })
                except json.JSONDecodeError:
                    continue
                
                if len(samples) >= limit:
                    break
    except Exception as e:
        raise SummarizationDatasetError(f"Error reading {filename}: {e}")

    return samples


def load_sample(dataset_id: str, sample_id: str) -> Dict[str, Any]:
    # Inefficient but simple linear scan, fine for small files (~200 lines) used here
    samples = load_samples(dataset_id, limit=9999)
    for s in samples:
        if str(s["id"]) == str(sample_id):
            return s
    raise SummarizationDatasetError(f"Sample {sample_id} not found in {dataset_id}")


def list_sample_previews(dataset_id: str) -> List[Dict[str, Any]]:
    samples = load_samples(dataset_id, limit=200) # Preview more samples
    previews = []
    for s in samples:
        previews.append({
            "id": s["id"],
            "title": s.get("title") or f"Sample {s['id']}",
            "preview": (s["source_text"] or "")[:100] + "...",
            "has_reference": bool(s.get("reference_summary"))
        })
    return previews


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _available_dataset_ids() -> List[str]:
    return [d["id"] for d in list_datasets()]

def _resolve_thresholds(dataset_id: Optional[str] = None) -> Tuple[float, float]:
    """
    Resolves metric thresholds. Simplified to use rough defaults or specific if known.
    """
    # Hardcoded simple defaults for the known datasets
    defaults = {
        "cnn_dailymail": (0.35, 0.72),
        "xsum": (0.30, 0.70),
        "samsum": (0.45, 0.78),
    }

    if dataset_id and dataset_id in defaults:
        return defaults[dataset_id]

    # Global defaults from env or fallback
    default_rouge_thresh = float(os.getenv("TEST_THRESH_ROUGE1", "0.20"))
    default_bert_thresh = float(os.getenv("TEST_THRESH_BERTF1", "0.65"))

    return default_rouge_thresh, default_bert_thresh


def _resolve_dataset_choice(raw_filter: Optional[str]) -> Optional[str]:
    if raw_filter is None:
        return None
    candidate = raw_filter.strip()
    if not candidate:
        return None
    
    available = _available_dataset_ids()
    if candidate in available:
        return candidate
        
    raise RuntimeError(
        f"Unknown dataset '{candidate}'. "
        f"Available options: {', '.join(available)}"
    )


def _build_prompt(source_text: str) -> str:
    return PROMPT_TEMPLATE.format(source_text=source_text)


def _ensure_source_text(sample: Dict[str, Any]) -> str:
    source = sample.get("source_text")
    if not source:
        raise RuntimeError(f"Sample {sample.get('id')} is missing source_text.")
    return source


def _ensure_reference(sample: Dict[str, Any]) -> Optional[str]:
    return sample.get("reference_summary")


def _build_judge_prompt(source_text: str, summary: str, reference_summary: Optional[str] = None) -> str:
    criteria = "\n".join(
        f"- {metric.replace('_', ' ').title()}"
        for metric in JUDGE_METRICS
    )
    
    reference_section = ""
    if reference_summary:
        reference_section = (
            "### Reference Summary (Ground Truth)\n"
            f"```\n{reference_summary}\n```\n\n"
        )

    return (
        "You are an impartial expert judge of summarization quality.\n"
        "Evaluate the summary with respect to the source text strictly according to the instructions.\n"
        "Follow these rules:\n"
        "1. Read the source text carefully.\n"
        "2. If a reference summary is provided, use it as a baseline for accuracy and coverage.\n"
        "3. For each dimension listed below, provide:\n"
        "   - A score from 1 to 5 (integers only; 1 = very poor, 3 = acceptable, 5 = excellent).\n"
        "   - A concise one-sentence explanation (<= 20 words) justifying the score.\n"
        "4. Return ONLY a single JSON object. Do not add explanations outside the JSON, code fences, or commentary.\n"
        "Dimensions:\n"
        f"{criteria}\n\n"
        "### Source Text\n"
        f"```\n{source_text}\n```\n\n"
        f"{reference_section}"
        "### Summary (To Evaluate)\n"
        f"```\n{summary}\n```\n\n"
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


def _scrape_judge_scores_regex(text: str) -> Dict[str, Any]:
    """Fallback method: regex-based scraping of scores and explanations."""
    results = {}
    for metric in JUDGE_METRICS:
        # 1. Find the metric block: "metric": { ... }
        # We look for "metric": up to next } or next "key":
        # The closing brace } is a reasonable delimiter since the format is nested.
        pattern = f'"{metric}"\\s*:\\s*{{(.*?)(?=\\}}\\s*(?:,|$))'
        # Fallback for lenient matching if braces are weird
        block_match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        
        if not block_match:
            # Try finding without outer braces? e.g. "metric": ... "score": 5
            pass
        else:
            content = block_match.group(1)
            entry = {}
            
            # 2. Extract score
            score_match = re.search(r'"score"\s*:\s*(\d+(?:\.\d+)?)', content)
            if score_match:
                entry["score"] = score_match.group(1) # will be coerced later
            
            # 3. Extract explanation
            # Try quoted first
            expl_match = re.search(r'"explanation"\s*:\s*"(.*?)"', content, re.DOTALL)
            if expl_match:
                entry["explanation"] = expl_match.group(1)
            else:
                # Try unquoted until comma or brace
                expl_match_unquote = re.search(r'"explanation"\s*:\s*([^,}]+)', content, re.DOTALL)
                if expl_match_unquote:
                     entry["explanation"] = expl_match_unquote.group(1).strip()
            
            if entry:
                results[metric] = entry
                
    return results


def _parse_judge_scores(raw_text: str) -> JudgeParsedScores:
    try:
        json_text = _extract_json_object(raw_text)
        payload = json.loads(json_text)
    except (ValueError, json.JSONDecodeError):
        # Fallback to regex scraping from the raw text (or extracted if possible)
        # Using raw_text might be safer if _extract_json_object failed too, 
        # but usually that function just finds header/footer braces.
        # Let's try scraping the whole raw text.
        payload = _scrape_judge_scores_regex(raw_text)
        if not payload:
             # If scraping also failed, re-raise or raise new error
             raise ValueError(f"Judge response could not be parsed as JSON or regex scraped: {raw_text!r}")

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
        # If we have 0 valid metrics, something is wrong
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
    reference_summary: Optional[str] = None,
) -> Tuple[
    Optional[JudgeParsedScores],
    Optional[Dict[str, float]],
]:
    judge_model = os.getenv(JUDGE_MODEL_ENV) or os.getenv("OPENROUTER_MODEL") or model
    temperature, max_tokens = _resolve_judge_generation_params()
    prompt = _build_judge_prompt(source_text, summary, reference_summary)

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
            reference_summary=reference_summary,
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

    available_ids = _available_dataset_ids()
    if not available_ids:
        raise RuntimeError("No summarization datasets found in Datasets folder.")

    chosen_dataset = dataset_id or available_ids[0]
    if chosen_dataset not in available_ids:
        # Fallback? Or strict error? simplified strict error
        raise RuntimeError(
            f"Unknown dataset '{chosen_dataset}'. "
            f"Available options: {', '.join(available_ids)}"
        )

    if sample_ids:
        # 1. Load samples from the "chosen" dataset primarily
        all_samples = load_samples(chosen_dataset, limit=9999)
        sample_map = {str(s["id"]): s for s in all_samples}
        
        samples = []
        missing_ids = []

        for sid in sample_ids:
            if str(sid) in sample_map:
                samples.append(sample_map[str(sid)])
            else:
                missing_ids.append(str(sid))
        
        # 2. If there are IDs from other datasets, find and load them efficiently
        if missing_ids:
            # Group by dataset to minimize file reads
            pending_loads: Dict[str, List[str]] = {}
            available = _available_dataset_ids()
            
            for mid in missing_ids:
                found_ds = None
                for candidate_ds in available:
                    if candidate_ds == chosen_dataset:
                        continue
                    # Check if ID starts with dataset name (e.g. cnn_dailymail_001 starts with cnn_dailymail)
                    if mid.startswith(candidate_ds + "_"):
                        found_ds = candidate_ds
                        break
                
                if found_ds:
                    if found_ds not in pending_loads:
                        pending_loads[found_ds] = []
                    pending_loads[found_ds].append(mid)
                else:
                    print(f"WARNING: Sample ID {mid} could not be mapped to any known dataset.")

            # Load the other datasets
            for ds_name, ids_to_fetch in pending_loads.items():
                try:
                    ds_data = load_samples(ds_name, limit=9999)
                    ds_map = {str(s["id"]): s for s in ds_data}
                    for mid in ids_to_fetch:
                        if mid in ds_map:
                            samples.append(ds_map[mid])
                        else:
                            print(f"WARNING: Sample ID {mid} not found in {ds_name} despite prefix match.")
                except Exception as e:
                    print(f"ERROR loading extra dataset {ds_name}: {e}")

    else:
        pool = load_samples(chosen_dataset, limit=max(max_samples, 50))
        # Random shuffle if not specified? Or just first N? Original code took first N from pool.
        # But 'load_samples' returns list in order.
        samples = pool[:max_samples]

    prepared: List[Dict[str, Any]] = []
    for sample in samples:
        row = dict(sample)
        row.setdefault("dataset", chosen_dataset)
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
        if dataset_id:
            return load_samples(dataset_id)
        # Load all? 
        all_samples = []
        for d in _available_dataset_ids():
            all_samples.extend(load_samples(d))
        return all_samples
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
        
    if example_id:
        exact = [r for r in pool if str(r.get("id")) == str(example_id)]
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

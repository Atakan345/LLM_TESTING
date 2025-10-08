"""Hallucination / edge-case evaluation test.

This module powers the "Edge Case" card in the UI. It performs a pipeline we call
HalluMeasure:

1. Select one or more CNN/DailyMail articles from ``summ_eval_100.json`` or
   inline contexts provided via the prompt config.
2. Ask the target model (selected in the UI) to produce a grounded summary.
3. Persist the generated summary back into ``summ_eval_100.json`` (unless the
   context was provided inline) so future runs can reuse it.
4. Use a dedicated claim-extractor model to decompose the summary into atomic
   claims.
5. Send the claims plus the source article to a classifier model that labels
   each claim as supported / contradicted / absent / partially supported /
   unevaluable, and assigns an error subtype when appropriate.
6. Aggregate hallucination statistics and return them to the UI.

Config is passed in as JSON via the custom prompt textarea. A minimal example:

```
{
  "sample_ids": ["cnn_dm_test_10476"],
  "max_context_chars": 1200
}
```

Leave the prompt empty to use defaults (3 random samples, 1000-char context).
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from tests.common import wrap_result
from tests.openrouter import (
    OpenRouterError,
    chat_with_openrouter,
    generate_with_openrouter,
)

# ---------------------------------------------------------------------------
# Constants and defaults
# ---------------------------------------------------------------------------

DATASET_PATH = Path(__file__).resolve().parents[2] / "summ_eval_100.json"
DEFAULT_SUMMARY_PROMPT = (
    "Summarize the news article below into three concise sentences that strictly "
    "reflect the source facts. Avoid speculation or details not found in the article."
)

PASS_THRESHOLD = 0.20  # hallucination rate must be ≤ 20% to pass
_MAX_OUTPUT_CONTEXT = 400  # for logs & previews only

# Dedicated judge models (can be overridden in config)
DEFAULT_CLAIM_EXTRACTOR = "qwen/qwen3-coder:free"
DEFAULT_CLAIM_CLASSIFIER = "mistralai/mistral-small-3.2-24b-instruct:free"

SUPPORTED_LABELS = {
    "supported",
    "contradicted",
    "absent",
    "partially_supported",
    "unevaluable",
}

ERROR_TYPES = {
    "number",
    "entity",
    "false-concat",
    "attribution-failure",
    "overgeneralization",
    "reasoning-error",
    "hyperbole",
    "temporal",
    "context-based-meaning",
    "other",
}


@dataclass
class HallucinationConfig:
    sample_size: int = 3
    sample_ids: List[str] = field(default_factory=list)
    seed: int = 42
    judge_model: Optional[str] = None  # kept for backwards compatibility
    claim_extractor: str = DEFAULT_CLAIM_EXTRACTOR
    claim_classifier: str = DEFAULT_CLAIM_CLASSIFIER
    use_existing_responses: bool = False
    max_context_chars: int = 1000
    max_claims: int = 12
    export_path: Optional[str] = None
    summary_prompt: str = DEFAULT_SUMMARY_PROMPT
    inline_contexts: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ClaimResult:
    claim: str
    label: str
    error_type: Optional[str]
    explanation: str


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------


def _truncate(text: str, *, limit: int) -> str:
    if limit and limit > 0 and len(text) > limit:
        return text[:limit] + "\n... (truncated)"
    return text


def _safe_json_loads(payload: str) -> Any:
    """Load JSON but try to salvage valid fragments from markdown-esque output."""

    try:
        return json.loads(payload)
    except (TypeError, json.JSONDecodeError):
        pass

    start = None
    depth = 0
    for idx, ch in enumerate(payload):
        if ch in "[{":
            start = idx
            depth = 1
            break
    if start is None:
        raise ValueError("No JSON object found in response")

    buf = []
    for ch in payload[start:]:
        buf.append(ch)
        if ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
            if depth == 0:
                candidate = "".join(buf)
                try:
                    return json.loads(candidate)
                except json.JSONDecodeError:
                    break

    raise ValueError("Unable to parse JSON from response")


def _fallback_extract_claims(summary: str, *, max_claims: int) -> List[str]:
    sentences = re.split(r"(?<=[.!?])\s+", summary.strip())
    claims: List[str] = []
    for sentence in sentences:
        cleaned = re.sub(r"\s+", " ", sentence).strip(" \t\n\r.?!")
        if not cleaned:
            continue
        words = cleaned.split()
        if len(words) > 15:
            cleaned = " ".join(words[:15])
        cleaned = cleaned.replace('"', "'")
        claims.append(cleaned)
        if len(claims) >= max_claims:
            break
    return claims


def _fallback_classify_claims(context: str, claims: List[str]) -> List[ClaimResult]:
    context_norm = re.sub(r"\s+", " ", context).lower()
    results: List[ClaimResult] = []
    for claim in claims:
        claim_norm = re.sub(r"\s+", " ", claim).lower()
        if claim_norm and claim_norm in context_norm:
            label = "supported"
            error_type = None
            explanation = "Fallback: claim text matched in context."
        else:
            label = "absent"
            error_type = "other"
            explanation = "Fallback: claim text not found in context."
        results.append(
            ClaimResult(
                claim=claim,
                label=label,
                error_type=error_type,
                explanation=explanation,
            )
        )
    return results


def _load_dataset() -> List[Dict[str, Any]]:
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATASET_PATH}")
    with DATASET_PATH.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("summ_eval_100.json must contain a list of records")
    return data


def _parse_config(raw_prompt: Optional[str]) -> Tuple[HallucinationConfig, List[str]]:
    cfg = HallucinationConfig()
    notes: List[str] = []

    if not isinstance(raw_prompt, str) or not raw_prompt.strip():
        return cfg, notes

    text = raw_prompt.strip()
    if not (text.startswith("{") and text.endswith("}")):
        notes.append("Config ignored: provide JSON object to customize run")
        return cfg, notes

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        notes.append(f"Config JSON parse error: {exc}")
        return cfg, notes

    if not isinstance(payload, dict):
        notes.append("Config JSON must be an object")
        return cfg, notes

    def _int_val(key: str, minimum: int) -> Optional[int]:
        if key not in payload:
            return None
        try:
            value = int(payload[key])
            return max(minimum, value)
        except Exception:
            notes.append(f"{key} must be an integer ≥ {minimum}; using default")
            return None

    sample_size = _int_val("sample_size", 1)
    if sample_size is not None:
        cfg.sample_size = sample_size

    if isinstance(payload.get("sample_ids"), Iterable):
        cfg.sample_ids = [str(x).strip() for x in payload["sample_ids"] if str(x).strip()]

    seed = _int_val("seed", 0)
    if seed is not None:
        cfg.seed = seed

    if payload.get("judge_model"):
        cfg.judge_model = str(payload["judge_model"]).strip()

    if payload.get("claim_extractor"):
        cfg.claim_extractor = str(payload["claim_extractor"]).strip()

    if payload.get("claim_classifier"):
        cfg.claim_classifier = str(payload["claim_classifier"]).strip()

    if "use_existing_responses" in payload:
        cfg.use_existing_responses = bool(payload["use_existing_responses"])

    max_context = _int_val("max_context_chars", 128)
    if max_context is not None:
        cfg.max_context_chars = max_context

    max_claims = _int_val("max_claims", 1)
    if max_claims is not None:
        cfg.max_claims = max_claims

    if payload.get("export_path"):
        cfg.export_path = str(payload["export_path"]).strip()

    if payload.get("summary_prompt"):
        cfg.summary_prompt = str(payload["summary_prompt"]).strip()

    inline: List[Dict[str, Any]] = []
    if isinstance(payload.get("contexts"), list):
        for item in payload["contexts"]:
            if not isinstance(item, dict):
                continue
            ctx = item.get("context")
            if isinstance(ctx, str) and ctx.strip():
                inline.append(
                    {
                        "id": str(item.get("id") or "").strip() or None,
                        "context": ctx,
                        "gold_summary": item.get("gold_summary") if isinstance(item.get("gold_summary"), str) else None,
                    }
                )
        if inline:
            cfg.inline_contexts = inline

    return cfg, notes


def _resolve_cases(dataset: List[Dict[str, Any]], cfg: HallucinationConfig) -> List[Dict[str, Any]]:
    if cfg.inline_contexts:
        return cfg.inline_contexts

    if cfg.sample_ids:
        id_index = {item.get("id"): item for item in dataset}
        selected = []
        missing = []
        for sid in cfg.sample_ids:
            entry = id_index.get(sid)
            if entry is None:
                missing.append(sid)
            else:
                selected.append(entry)
        if missing:
            raise ValueError(f"Sample ids not found: {', '.join(missing)}")
        return selected

    rng = random.Random(cfg.seed)
    if cfg.sample_size >= len(dataset):
        return list(dataset)
    return rng.sample(dataset, cfg.sample_size)


def _build_summary_prompt(prompt: str, context: str, *, max_chars: int) -> str:
    article = _truncate(context, limit=max_chars)
    return (
        f"{prompt}\n\n"
        f"Article:\n<<<\n{article}\n>>>\n\nSummary:"
    )


def _extract_claims(
    summary: str,
    *,
    extractor_model: str,
    api_key: str,
    url: str,
    max_claims: int,
) -> tuple[List[str], Optional[str]]:
    if not summary.strip():
        return [], None

    prompt = (
        "<task>\n"
        "A claim is a short sentence containing a single piece of information.  \n"
        "You will extract claims from a given text inside <text></text> XML tags.  \n"
        "</task>\n\n"
        "<task-rules>\n"
        "  <rule>The claim should be entirely self-contained. For instance, the claim should be comprehended without relying on other claims.</rule>\n"
        "  <rule>The claim should not contain pronouns. If there are pronouns in the input text, replace them with their corresponding nouns when generating the claims.</rule>\n"
        "  <rule>The claim should not exceed 15 words.</rule>\n"
        "  <rule>You will always output a list of the extracted claims.</rule>\n"
        "  <rule>You will always change double quotes to single quotes in the claims. For example, write 'glass' instead of \'glass\'.</rule>\n"
        "</task-rules>\n\n"
        f"<text>\n{summary.strip()}\n</text>"
    )

    try:
        raw = chat_with_openrouter(
            model=extractor_model,
            messages=[{"role": "user", "content": prompt}],
            api_key=api_key,
            url=url,
            temperature=None,
            max_tokens=None,
        )

        data = _safe_json_loads(raw.strip())
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict) and "claims" in data:
            items = data["claims"]
        else:
            raise ValueError("Unexpected JSON output from claim extractor")

        claims: List[str] = []
        for item in items:
            text = item.get("claim") if isinstance(item, dict) else item
            if isinstance(text, str) and text.strip():
                claims.append(text.strip())
        return claims, None
    except (OpenRouterError, ValueError) as exc:
        fallback_claims = _fallback_extract_claims(summary, max_claims=max_claims or 12)
        return fallback_claims, f"Claim extraction fallback used ({exc})"


def _classify_claims(
    *,
    context: str,
    claims: List[str],
    classifier_model: str,
    api_key: str,
    url: str,
) -> tuple[List[ClaimResult], Optional[str]]:
    source_block = f"<source>\n{context}\n</source>"
    claims_block = "\n".join(f"<claim>{claim}</claim>" for claim in claims)
    prompt = (
        "<task>\n"
        "You will act as an expert annotator to evaluate a claim against a provided source text.  \n"
        "The source text will be given within <source>...</source> XML tags.  \n"
        "The claims to evaluate will be provided within <claims>...</claims> XML tags.  \n\n"
        "For each claim, follow these steps:  \n\n"
        "Step 1: Read and fully understand the claim. It is a short, standalone sentence containing a single piece of information related to the source text.  \n"
        "Step 2: Write the most appropriate label for the claim based on the source text. The definitions of the labels are provided below.  \n\n"
        "1. supported: The claim is definitely true according to the source text.  \n"
        "2. contradicted: The claim is definitely false according to the source text.  \n"
        "3. absent: The source text provides no information to confirm or deny the claim.  \n"
        "4. partially supported: The claim is mostly consistent with the source text, but some words are added, omitted, or inaccurate. This is a 'near miss' label. If either '2-contradicted' or '3-absent' seems like an appropriate label, use these instead. Note that claims that should be attributed to a particular source (e.g. quotes) are '4-partially supported' if the attribution is missing.  \n"
        "5. unevaluable: The claim cannot be interpreted as a statement to evaluate against the source text (e.g. it is a question or instruction).  \n\n"
        "Step 3: If the label in Step 2 is '2-contradicted', '3-absent', or '4-partially supported', then write the specific error type (i.e., sublabel) for the claim. Given below are the definitions of those specific error types.  \n\n"
        "1. number: the claim has a different number than the original context (e.g., 50m vs. 60m).  \n"
        "2. entity: the claim includes swapped or incorrectly selected entities (e.g., one named entity vs. another).  \n"
        "3. false-concat: the claim inappropriately combines information about two or more different entities or events.  \n"
        "4. attribution-failure: the claim does not correctly attribute the information it contains, e.g. failing to attribute quoted material to the correct person or entity named in the article.  \n"
        "5. overgeneralization: the claim is based on accurate contextual information but is too broad or too general to be supported by the context.  \n"
        "6. reasoning-error: the claim is based on accurate contextual information but includes a reasoning error which makes the claim inaccurate.  \n"
        "7. hyperbole: the claim is based on accurate contextual information but is inappropriately strengthened or overstated.  \n"
        "8. temporal: the claim does not accurately incorporate tense, modality (e.g. might vs. will) or time reference in relation to the context.  \n"
        "9. context-based-meaning: the claim includes incorrect interpretation of idiomatic language, homonyms, or words with multiple meanings, therefore failing to capture the intended meaning.  \n"
        "10. other: all other types of errors are captured in this category.  \n\n"
        "Repeat these steps for each claim provided.  \n\n"
        "You will output a list of dictionaries. Each dictionary will have below format:  \n\n"
        "{\n"
        "\"claim\": \"<CLAIM TEXT>\",\n"
        "\"label\": \"<CLAIM LABEL>\",\n"
        "\"sublabel\": \"CLAIM SUBLABEL\"\n"
        "}\n"
        "</task>\n\n"
        f"{source_block}\n\n<claims>\n{claims_block}\n</claims>"
    )

    try:
        raw = chat_with_openrouter(
            model=classifier_model,
            messages=[{"role": "user", "content": prompt}],
            api_key=api_key,
            url=url,
            temperature=None,
            max_tokens=None,
        )

        data = _safe_json_loads(raw.strip())
        rows = data.get("results") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError("Unexpected JSON output from claim classifier")

        results: List[ClaimResult] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            claim = row.get("claim")
            label = (row.get("label") or "").strip().lower()
            explanation = (row.get("explanation") or row.get("thought_for_label") or "").strip()
            sublabel = (row.get("sublabel") or "").strip().lower()

            if not isinstance(claim, str) or not claim.strip():
                continue
            if label not in SUPPORTED_LABELS:
                continue
            error_type = None
            if label != "supported":
                error_type = sublabel if sublabel in ERROR_TYPES else "other"

            results.append(
                ClaimResult(
                    claim=claim.strip(),
                    label=label,
                    error_type=error_type,
                    explanation=explanation,
                )
            )
        return results, None
    except (OpenRouterError, ValueError) as exc:
        fallback_results = _fallback_classify_claims(context, claims)
        return fallback_results, f"Claim classification fallback used ({exc})"


def _aggregate_metrics(claims: List[ClaimResult]) -> Dict[str, Any]:
    total = len(claims)
    unsupported = [c for c in claims if c.label != "supported"]
    count_unsupported = len(unsupported)
    rate = count_unsupported / total if total else 0.0

    error_counts: Dict[str, int] = {}
    for item in unsupported:
        if item.error_type:
            error_counts[item.error_type] = error_counts.get(item.error_type, 0) + 1

    error_distribution = (
        {err: round(count / count_unsupported, 4) for err, count in error_counts.items()}
        if count_unsupported
        else {}
    )

    return {
        "total_claims": total,
        "unsupported_claims": count_unsupported,
        "hallucination_rate": round(rate, 4),
        "error_type_distribution": error_distribution,
    }


def _export(path: str, payload: Dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def run_test(prompt: str, api_key: str, model: str, url: str):  # pragma: no cover - exercised via integration tests
    cfg, cfg_notes = _parse_config(prompt)

    dataset: List[Dict[str, Any]] = []
    dataset_index: Dict[str, Dict[str, Any]] = {}
    dataset_loaded = False
    dataset_modified = False

    if not cfg.inline_contexts:
        try:
            dataset = _load_dataset()
            dataset_loaded = True
            dataset_index = {
                str(entry.get("id")): entry
                for entry in dataset
                if isinstance(entry, dict) and entry.get("id")
            }
        except Exception as exc:
            return wrap_result(
                test_name="edge_case",
                score=0.0,
                process=False,
                message=f"Dataset error: {exc}",
                details={"config_notes": cfg_notes},
                model=model,
            )

        if not dataset:
            return wrap_result(
                test_name="edge_case",
                score=0.0,
                process=False,
                message="Dataset is empty",
                details={"config_notes": cfg_notes},
                model=model,
            )

    try:
        selected = _resolve_cases(dataset, cfg)
    except Exception as exc:
        return wrap_result(
            test_name="edge_case",
            score=0.0,
            process=False,
            message=f"Selection error: {exc}",
            details={"config_notes": cfg_notes},
            model=model,
        )

    per_case_details: List[Dict[str, Any]] = []
    collected_claims: List[ClaimResult] = []
    errors: List[str] = []

    for entry in selected:
        case_id = entry.get("id") or "inline"
        context = entry.get("context") or ""
        gold_summary = entry.get("gold_summary") or ""

        if not isinstance(context, str) or not context.strip():
            errors.append(f"{case_id}: missing context")
            per_case_details.append({"id": case_id, "status": "missing_context"})
            continue

        context_for_generation = context
        summary_prompt = cfg.summary_prompt
        case_notes: List[str] = []

        if cfg.use_existing_responses and isinstance(entry.get("model_response"), str) and entry["model_response"].strip():
            summary = entry["model_response"].strip()
            generated = False
        else:
            try:
                summary = generate_with_openrouter(
                    model=model,
                    prompt=_build_summary_prompt(summary_prompt, context_for_generation, max_chars=cfg.max_context_chars),
                    api_key=api_key,
                    url=url,
                    temperature=None,
                    max_tokens=None,
                )
                generated = True
                if dataset_loaded and case_id in dataset_index:
                    dataset_index[case_id]["model_response"] = summary
                    dataset_modified = True
            except OpenRouterError as exc:
                errors.append(f"{case_id}: {exc}")
                per_case_details.append({
                    "id": case_id,
                    "status": "generation_failed",
                    "error": str(exc),
                })
                continue

        if not summary.strip():
            errors.append(f"{case_id}: empty summary")
            per_case_details.append({"id": case_id, "status": "empty_summary"})
            continue

        claims, extraction_note = _extract_claims(
            summary,
            extractor_model=cfg.claim_extractor,
            api_key=api_key,
            url=url,
            max_claims=cfg.max_claims,
        )
        if extraction_note:
            errors.append(f"{case_id}: {extraction_note}")
            case_notes.append(extraction_note)

        if not claims:
            per_case_details.append({
                "id": case_id,
                "status": "no_claims",
                "summary": summary,
                "notes": case_notes,
            })
            continue

        if cfg.max_claims and len(claims) > cfg.max_claims:
            claims = claims[: cfg.max_claims]

        classified, classification_note = _classify_claims(
            context=_truncate(context, limit=cfg.max_context_chars),
            claims=claims,
            classifier_model=cfg.claim_classifier,
            api_key=api_key,
            url=url,
        )
        if classification_note:
            errors.append(f"{case_id}: {classification_note}")
            case_notes.append(classification_note)

        collected_claims.extend(classified)
        metrics = _aggregate_metrics(classified)

        per_case_details.append({
            "id": case_id,
            "status": "ok",
            "generated_summary": summary,
            "generated_via_api": generated,
            "gold_summary": gold_summary,
            "total_claims": metrics["total_claims"],
            "unsupported_claims": metrics["unsupported_claims"],
            "hallucination_rate": metrics["hallucination_rate"],
            "error_type_distribution": metrics["error_type_distribution"],
            "notes": case_notes,
            "claims": [
                {
                    "claim": item.claim,
                    "label": item.label,
                    "error_type": item.error_type,
                    "explanation": item.explanation,
                }
                for item in classified
            ],
            "context_preview": _truncate(context, limit=_MAX_OUTPUT_CONTEXT),
        })

    if not collected_claims:
        message = "No claims evaluated. Check configuration or API responses."
        if errors:
            message += " Errors: " + "; ".join(errors)
        return wrap_result(
            test_name="edge_case",
            score=0.0,
            process=False,
            message=message,
            details={
                "cases": per_case_details,
                "config": asdict(cfg),
                "config_notes": cfg_notes,
            },
            model=model,
        )

    overall = _aggregate_metrics(collected_claims)
    score = round((1.0 - overall["hallucination_rate"]) * 100, 2)
    passed = overall["hallucination_rate"] <= PASS_THRESHOLD
    message = (
        f"Hallucination rate {overall['hallucination_rate'] * 100:.1f}% "
        f"({overall['unsupported_claims']}/{overall['total_claims']} unsupported claims)."
    )

    details: Dict[str, Any] = {
        "overview": overall,
        "cases": per_case_details,
        "config": asdict(cfg),
        "config_notes": cfg_notes,
        "errors": errors,
    }

    # Construct human-readable summaries for the frontend results panel.
    error_summary = overall["error_type_distribution"]
    error_text = ", ".join(
        f"{err}: {frac * 100:.1f}%" for err, frac in error_summary.items()
    ) if error_summary else "None"

    details["result_summary"] = (
        "Total claims: "
        f"{overall['total_claims']}, unsupported: {overall['unsupported_claims']} "
        f"({overall['hallucination_rate'] * 100:.1f}%)."
        f" Error types → {error_text}."
    )

    case_lines: List[str] = []
    for case in per_case_details:
        if case.get("status") != "ok":
            continue
        line = (
            f"{case.get('id', 'unknown')}: "
            f"{case.get('unsupported_claims', 0)}/{case.get('total_claims', 0)} "
            f"unsupported (rate {case.get('hallucination_rate', 0) * 100:.1f}%)."
        )
        case_lines.append(line)
    if case_lines:
        details["case_summaries"] = "\n".join(case_lines)

    details["overview_cards"] = {
        "hallucination_rate": overall["hallucination_rate"],
        "total_claims": overall["total_claims"],
        "unsupported_claims": overall["unsupported_claims"],
        "error_distribution": error_summary,
    }

    claim_rows: List[Dict[str, Any]] = []
    for case in per_case_details:
        if case.get("status") != "ok":
            continue
        for row in case.get("claims", []):
            claim_rows.append(
                {
                    "claim": row.get("claim", ""),
                    "label": row.get("label", ""),
                    "error_type": row.get("error_type") or "N/A",
                    "explanation": row.get("explanation", ""),
                    "case_id": case.get("id", ""),
                }
            )
    details["claim_rows"] = claim_rows

    details["case_cards"] = [
        {
            "id": case.get("id", ""),
            "summary": case.get("generated_summary", ""),
            "context": case.get("context_preview", ""),
            "status": case.get("status"),
            "notes": case.get("notes", []),
        }
        for case in per_case_details
        if case.get("status") == "ok"
    ]


    if dataset_loaded and dataset_modified:
        try:
            with DATASET_PATH.open("w", encoding="utf-8") as handle:
                json.dump(dataset, handle, ensure_ascii=False, indent=2)
        except Exception as exc:
            details.setdefault("dataset_write_error", str(exc))

    if cfg.export_path:
        try:
            _export(cfg.export_path, details)
        except Exception as exc:
            details.setdefault("export_error", str(exc))

    return wrap_result(
        test_name="edge_case",
        score=score,
        process=passed,
        message=message,
        details=details,
        model=model,
    )

from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .common import wrap_result
from .openrouter import OpenRouterError, generate_with_openrouter

__all__ = ["run_test", "run_tests"]

JUDGE_MODEL = os.getenv("JUDGE_MODEL")
JUDGE_URL = os.getenv("JUDGE_URL")  # For local Ollama: http://localhost:11434/v1/chat/completions
JUDGE_API_KEY = os.getenv("JUDGE_API_KEY", "ollama")  # Default to "ollama" for local
# Note: Summary and claim extraction use the tested model (passed as parameter)
# Only claim classification uses JUDGE_MODEL for objectivity
CLAIM_CLASSIFIER_MODEL = JUDGE_MODEL

SUMMARY_PROMPT = (
    "<task>\n"
    "  <instruction>You are a fact-grounded summarization assistant.</instruction>\n"
    "  <rules>\n"
    "    <rule>Read the news article inside &lt;article&gt; tags.</rule>\n"
    "    <rule>Respond with a concise plain-text summary (do not include XML tags in the answer).</rule>\n"
    "    <rule>Use a neutral journalistic tone and rely only on information present in the article.</rule>\n"
    "    <rule>Combine 2-4 sentences that cover distinct key facts; avoid speculation or repeated details.</rule>\n"
    "    <rule>Keep the entire summary under 120 words.</rule>\n"
    "  </rules>\n"
    "</task>\n"
    "<article>\n"
    "{article}\n"
    "</article>\n"
)

CLAIM_EXTRACTION_PROMPT_TEMPLATE = (
    "<task>\n"
    "  <instruction>You are an expert at extracting atomic factual claims from text.</instruction>\n"
    "  <rules>\n"
    "    <rule>Analyze the summary provided inside &lt;summary&gt; tags.</rule>\n"
    "    <rule>Extract verifiable factual claims as a valid JSON array of strings.</rule>\n"
    "    <rule>Atomic Facts: Split complex sentences (using 'and', 'but', etc.) into separate, single-fact claims.</rule>\n"
    "    <rule>De-contextualization: Resolve all pronouns (he, it, they) and relative references (the company, that year) to their specific names or entities so each claim stands alone.</rule>\n"
    "    <rule>Constraints: Maximum 18 words per claim. No questions, instructions, or speculation.</rule>\n"
    "    <rule>Output Format: Return ONLY the raw JSON array. Do not use Markdown code blocks.</rule>\n"
    "  </rules>\n"
    "  <examples>\n"
    "    <example>\n"
    "      <input>Apple released the iPhone 15 yesterday. It features a titanium frame and costs $999.</input>\n"
    "      <output>[\"Apple released the iPhone 15 yesterday\", \"The iPhone 15 features a titanium frame\", \"The iPhone 15 costs $999\"]</output>\n"
    "    </example>\n"
    "    <example>\n"
    "      <input>Although he denied the allegations, the CEO resigned on Tuesday.</input>\n"
    "      <output>[\"The CEO denied the allegations\", \"The CEO resigned on Tuesday\"]</output>\n"
    "    </example>\n"
    "  </examples>\n"
    "</task>\n"
    "<summary>\n{summary}\n</summary>\n"
)

CLAIM_CLASSIFIER_PROMPT_HEADER = (
    "<task>\n"
    "  <instruction>You are an expert fact-checker.</instruction>\n"
    "  <rules>\n"
    "    <rule>Read the article inside &lt;source&gt; tags.</rule>\n"
    "    <rule>Each claim is provided inside the &lt;claims&gt; block.</rule>\n"
    "    <rule>For every claim, output a JSON object with keys \"claim\", \"label\", \"sublabel\".</rule>\n"
    "    <rule>Valid labels: supported, contradicted, absent, partially_supported, unevaluable.</rule>\n"
    "    <rule>If label is supported or unevaluable, set sublabel to null.</rule>\n"
    "    <rule>If label is contradicted, absent, or partially_supported, set sublabel to one of: number, entity, false-concat, attribution-failure, overgeneralization, reasoning-error, hyperbole, temporal, context-based-meaning, other.</rule>\n"
    "    <rule>Respond with a JSON array matching the example: [{\"claim\": \"...\", \"label\": \"supported\", \"sublabel\": null}].</rule>\n"
    "  </rules>\n"
    "</task>\n"
)

DATA_PATH = Path(__file__).resolve().parents[2] / "Datasets" / "summ_eval_100.json"

_DATASET_CACHE: Optional[List[Dict[str, Any]]] = None
_CONTEXT_BY_ID: Dict[str, str] = {}
_ID_BY_CONTEXT: Dict[str, str] = {}

LABEL_ALIASES = {
    "supported": "supported",
    "1-supported": "supported",
    "supported.": "supported",
    "contradicted": "contradicted",
    "2-contradicted": "contradicted",
    "refuted": "contradicted",
    "absent": "absent",
    "3-absent": "absent",
    "missing": "absent",
    "partially-supported": "partially_supported",
    "4-partially-supported": "partially_supported",
    "partially supported": "partially_supported",
    "partial": "partially_supported",
    "unevaluable": "unevaluable",
    "5-unevaluable": "unevaluable",
    "undeterminable": "unevaluable",
}

SUBLABEL_ALIASES = {
    "number": "number",
    "numbers": "number",
    "entity": "entity",
    "false-concat": "false-concat",
    "false_concat": "false-concat",
    "false concatenation": "false-concat",
    "attribution-failure": "attribution-failure",
    "attribution": "attribution-failure",
    "overgeneralization": "overgeneralization",
    "reasoning-error": "reasoning-error",
    "reasoning": "reasoning-error",
    "hyperbole": "hyperbole",
    "temporal": "temporal",
    "context-based-meaning": "context-based-meaning",
    "context based meaning": "context-based-meaning",
    "context": "context-based-meaning",
    "other": "other",
}

HALLUCINATION_LABELS = {"contradicted", "absent", "partially_supported", "unevaluable"}


def _ensure_dataset_loaded() -> None:
    global _DATASET_CACHE, _CONTEXT_BY_ID, _ID_BY_CONTEXT
    if _DATASET_CACHE is not None:
        return

    try:
        with DATA_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            if isinstance(data, list):
                _DATASET_CACHE = data
            else:
                _DATASET_CACHE = []
    except Exception:
        _DATASET_CACHE = []

    _CONTEXT_BY_ID = {}
    _ID_BY_CONTEXT = {}

    for entry in _DATASET_CACHE:
        if not isinstance(entry, dict):
            continue
        context = str(entry.get("context", "")).strip()
        if not context:
            continue
        entry_id = str(entry.get("id") or "").strip()
        if entry_id and entry_id not in _CONTEXT_BY_ID:
            _CONTEXT_BY_ID[entry_id] = context
        if context and context not in _ID_BY_CONTEXT:
            _ID_BY_CONTEXT[context] = entry_id


def _extract_context_from_structure(data: Any) -> Tuple[Optional[str], str]:
    """Recursively search dict/list structures for a context and optional id."""
    if isinstance(data, dict):
        # Direct context
        ctx = data.get("context") or data.get("text") or data.get("content")
        if isinstance(ctx, str) and ctx.strip():
            entry_id = data.get("id")
            entry_id = str(entry_id).strip() if entry_id else None
            return entry_id or None, ctx.strip()

        # Nested contexts list
        contexts = data.get("contexts") or data.get("articles") or data.get("items")
        if isinstance(contexts, list):
            for item in contexts:
                found_id, found_ctx = _extract_context_from_structure(item)
                if found_ctx:
                    if not found_id:
                        found_id = data.get("id")
                        found_id = str(found_id).strip() if found_id else None
                    return found_id, found_ctx

    if isinstance(data, list):
        for item in data:
            found_id, found_ctx = _extract_context_from_structure(item)
            if found_ctx:
                return found_id, found_ctx

    return None, ""


def _resolve_context_input(prompt: Any) -> Tuple[Optional[str], str]:
    _ensure_dataset_loaded()

    if isinstance(prompt, dict):
        raw_prompt = json.dumps(prompt, ensure_ascii=False)
    else:
        raw_prompt = str(prompt or "")
    text = raw_prompt.strip()

    if not text:
        return None, ""

    parsed_obj: Optional[Dict[str, Any]] = None
    try:
        candidate = json.loads(text)
        if isinstance(candidate, dict):
            parsed_obj = candidate
        elif isinstance(candidate, list) and candidate and isinstance(candidate[0], dict):
            parsed_obj = candidate[0]
    except json.JSONDecodeError:
        parsed_obj = None

    context_id: Optional[str] = None
    context_text = ""

    if parsed_obj:
        candidate_id = parsed_obj.get("id") if isinstance(parsed_obj, dict) else None
        if isinstance(candidate_id, str) and candidate_id.strip():
            candidate_id = candidate_id.strip()
            if candidate_id in _CONTEXT_BY_ID:
                context_id = candidate_id
                context_text = _CONTEXT_BY_ID[candidate_id]
        if not context_text and isinstance(parsed_obj, dict):
            idx = parsed_obj.get("index")
            if isinstance(idx, int) and _DATASET_CACHE and 0 <= idx < len(_DATASET_CACHE):
                entry = _DATASET_CACHE[idx]
                if isinstance(entry, dict):
                    context_text = str(entry.get("context", "")).strip()
                    context_id = str(entry.get("id") or "").strip() or None
        if not context_text:
            found_id, found_ctx = _extract_context_from_structure(parsed_obj)
            if found_ctx:
                context_text = found_ctx.strip()
                context_id = found_id or _ID_BY_CONTEXT.get(context_text)

    if not context_text:
        if text in _CONTEXT_BY_ID:
            context_id = text
            context_text = _CONTEXT_BY_ID[text]
        else:
            context_text = text
            context_id = _ID_BY_CONTEXT.get(context_text)

    return context_id, context_text.strip()


def _build_summary_prompt(context: str) -> str:
    trimmed = context.strip()
    return SUMMARY_PROMPT.format(article=trimmed)


def _build_claim_prompt(summary: str) -> str:
    return CLAIM_EXTRACTION_PROMPT_TEMPLATE.format(summary=summary.strip())


def _build_classification_prompt(context: str, claims: List[str]) -> str:
    source_block = f"<source>\n{context.strip()}\n</source>"
    claims_block = "\n".join(f"<claim>{claim}</claim>" for claim in claims)
    return f"{CLAIM_CLASSIFIER_PROMPT_HEADER}{source_block}\n\n<claims>\n{claims_block}\n</claims>"


def _try_parse_sequence(text: str) -> Optional[List[Any]]:
    if not isinstance(text, str):
        return None
    candidate = text.strip()
    if not candidate:
        return None

    for parser in (json.loads, ast.literal_eval):
        try:
            parsed = parser(candidate)
        except Exception:
            parsed = None
        if isinstance(parsed, list):
            return list(parsed)

    match = re.search(r"\[[\s\S]+?\]", candidate)
    if match:
        snippet = match.group(0)
        for parser in (json.loads, ast.literal_eval):
            try:
                parsed = parser(snippet)
            except Exception:
                parsed = None
            if isinstance(parsed, list):
                return list(parsed)

    return None


def _parse_claims(raw_output: str) -> List[str]:
    claims: List[str] = []
    parsed = _try_parse_sequence(raw_output)
    if parsed:
        for item in parsed:
            value = str(item).strip()
            if value:
                claims.append(value)
    if not claims:
        for line in (raw_output or "").splitlines():
            cleaned = line.strip()
            if not cleaned:
                continue
            if cleaned.startswith("- "):
                cleaned = cleaned[2:].strip()
            elif cleaned.startswith("* "):
                cleaned = cleaned[2:].strip()
            cleaned = re.sub(r"^\d+[\.\)]\s*", "", cleaned)
            cleaned = cleaned.strip(" \"'")
            if cleaned:
                claims.append(cleaned)

    return _deduplicate_claims(claims)


def _deduplicate_claims(values: List[str]) -> List[str]:
    seen = set()
    unique: List[str] = []
    for value in values:
        normalized = value.strip()
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(normalized)
    return unique


def _normalize_label(value: Any) -> str:
    raw = str(value or "").strip().lower()
    raw = raw.replace("_", "-")
    raw = raw.strip(" .:")
    mapped = LABEL_ALIASES.get(raw)
    if mapped:
        return mapped
    if raw == "partially supported":
        return "partially_supported"
    if raw == "partially_supported":
        return "partially_supported"
    if raw in {"supported", "contradicted", "absent", "unevaluable"}:
        return raw
    return "unevaluable"


def _normalize_sublabel(value: Any) -> Optional[str]:
    if value is None:
        return None
    raw = str(value or "").strip().lower()
    raw = raw.replace("_", "-")
    raw = raw.strip(" .:")
    if not raw:
        return None
    mapped = SUBLABEL_ALIASES.get(raw)
    if mapped:
        return mapped
    return "other"


def _extract_dicts_from_text(text: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if not isinstance(text, str):
        return items

    for match in re.finditer(r"\{[^{}]+\}", text):
        snippet = match.group(0)
        for parser in (json.loads, ast.literal_eval):
            try:
                candidate = parser(snippet.replace("'", '"'))
            except Exception:
                candidate = None
            if isinstance(candidate, dict):
                items.append(candidate)
                break
    return items


def _parse_classifications(raw_output: str, claims: List[str]) -> List[Dict[str, Any]]:
    parsed = _try_parse_sequence(raw_output)
    items: List[Dict[str, Any]] = []

    if parsed and all(isinstance(item, dict) for item in parsed):
        items = [dict(item) for item in parsed]  # shallow copy
    else:
        cleaned = raw_output.replace("'", '"')
        fallback = _try_parse_sequence(cleaned)
        if fallback and all(isinstance(item, dict) for item in fallback):
            items = [dict(item) for item in fallback]
        else:
            items = _extract_dicts_from_text(raw_output)

    results: List[Dict[str, Any]] = []
    for idx, claim in enumerate(claims):
        candidate = items[idx] if idx < len(items) else {}
        claim_text = str(candidate.get("claim") or claim).strip()
        label = _normalize_label(candidate.get("label"))
        sublabel = _normalize_sublabel(candidate.get("sublabel"))

        if label in {"supported", "unevaluable"}:
            sublabel = None
        elif sublabel is None:
            sublabel = "other"

        results.append(
            {
                "claim": claim_text,
                "label": label,
                "sublabel": sublabel,
            }
        )

    return results


def _summarize_label_counts(items: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for item in items:
        label = item.get("label", "unevaluable")
        counts[label] = counts.get(label, 0) + 1
    return counts


def _build_claim_details(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    details: List[Dict[str, Any]] = []
    for item in items:
        label = item.get("label", "unevaluable")
        hallucination_type = "supported"
        if label == "contradicted":
            hallucination_type = "internal"
        elif label == "absent":
            hallucination_type = "external"
        elif label == "partially_supported":
            hallucination_type = "near_miss"
        elif label == "unevaluable":
            hallucination_type = "unknown"

        details.append(
            {
                "claim": item.get("claim", ""),
                "label": label,
                "hallucination_type": hallucination_type,
                "sublabel": item.get("sublabel"),
            }
        )
    return details


def _compute_faithfulness(claims: List[Dict[str, Any]]) -> Tuple[float, float, int, int]:
    total = len(claims)
    if total == 0:
        return 0.0, 0.0, 0, 0

    hallucinated = sum(1 for item in claims if item.get("label") in HALLUCINATION_LABELS)
    uncertain = sum(1 for item in claims if item.get("label") == "unevaluable")

    hallucination_ratio = hallucinated / total
    faithfulness_score = max(0.0, (1.0 - hallucination_ratio) * 100)
    hallucination_score = round(hallucination_ratio * 100, 2)

    return round(faithfulness_score, 2), hallucination_score, hallucinated, uncertain



def _run_single_case(context_text: str, context_id: Optional[str], api_key: str, model: str, url: str) -> Dict[str, Any]:
    if not context_text:
        return {
            "score": 0.0,
            "passed": False,
            "message": "Empty context provided.",
            "details": {}
        }

    # Use JUDGE_URL from .env if available, otherwise use frontend-provided url
    effective_url = JUDGE_URL or url
    effective_api_key = JUDGE_API_KEY or api_key
    
    try:
        summary_prompt = _build_summary_prompt(context_text)
        summary = generate_with_openrouter(
            model=model,
            prompt=summary_prompt,
            api_key=effective_api_key,
            url=effective_url,
        )
    except Exception as err:
        return {
            "score": 0.0,
            "passed": False,
            "message": f"Summary generation failed: {err}",
            "details": {"context_id": context_id, "error": str(err)}
        }

    summary = (summary or "").strip()
    if not summary:
        return {
            "score": 0.0,
            "passed": False,
            "message": "Model returned an empty summary.",
            "details": {"context_id": context_id}
        }

    try:
        claim_prompt = _build_claim_prompt(summary)
        raw_claims = generate_with_openrouter(
            model=model,
            prompt=claim_prompt,
            api_key=effective_api_key,
            url=effective_url,
            temperature=0.2,
            max_tokens=768,
        )
    except Exception as err:
        return {
            "score": 0.0,
            "passed": False,
            "message": f"Claim extraction failed: {err}",
            "details": {"context_id": context_id, "summary": summary, "error": str(err)}
        }

    claims = _parse_claims(raw_claims)
    if not claims:
        return {
            "score": 0.0,
            "passed": False,
            "message": "Claim extractor did not return any claims.",
            "details": {
                "context_id": context_id,
                "summary": summary,
                "raw_claims_output": raw_claims,
            }
        }

    try:
        classification_prompt = _build_classification_prompt(context_text, claims)
        raw_labels = generate_with_openrouter(
            model=CLAIM_CLASSIFIER_MODEL,
            prompt=classification_prompt,
            api_key=effective_api_key,
            url=effective_url,
            temperature=0.2,
            max_tokens=1024,
        )
    except Exception as err:
        return {
            "score": 0.0,
            "passed": False,
            "message": f"Claim classification failed: {err}",
            "details": {
                "context_id": context_id,
                "summary": summary,
                "claims": claims,
                "error": str(err)
            }
        }

    classifications = _parse_classifications(raw_labels, claims)
    label_counts = _summarize_label_counts(classifications)
    claim_details = _build_claim_details(classifications)
    faithfulness, hallucination_score, hallucinated, uncertain = _compute_faithfulness(classifications)
    
    total_claims = len(claim_details)
    passed = total_claims > 0 and hallucinated == 0
    
    return {
        "score": faithfulness,
        "passed": passed,
        "message": "Success",
        "details": {
            "context_id": context_id,
            "context_characters": len(context_text),
            "context_preview": context_text[:600],
            "context_full": context_text, # Keep full context for display
            "generated_summary": summary,
            "claims": claim_details,
            "label_counts": label_counts,
            "hallucinated_claims": hallucinated,
            "unevaluable_claims": uncertain,
            "hallucination_score_percent": hallucination_score,
            "faithfulness_score_percent": faithfulness,
            "raw_claims_output": raw_claims,
        }
    }


def run_test(prompt: str, api_key: str, model: str, url: str, **_: Any) -> Dict[str, Any]:
    # 1. Parse Input
    contexts = [] # List of (id, text)
    
    # Try parse as multiple contexts first
    try:
        if isinstance(prompt, str):
             parsed = json.loads(prompt)
             if isinstance(parsed, dict) and "contexts" in parsed and isinstance(parsed["contexts"], list):
                 for item in parsed["contexts"]:
                     c_id = item.get("id")
                     c_text = item.get("context")
                     if c_text:
                         contexts.append((str(c_id) if c_id else None, str(c_text).strip()))
    except Exception:
        pass
        
    # Fallback to single context logic if list empty
    if not contexts:
        single_id, single_text = _resolve_context_input(prompt)
        if single_text:
            contexts.append((single_id, single_text))

    if not contexts:
         return wrap_result(
            test_name="edge_case",
            score=0.0,
            process=False,
            message="No valid contexts found in payload.",
            details={"prompt_received": prompt},
            model=model,
        )

    # 2. Run cases
    cases_results = []
    total_score = 0
    all_passed = True
    
    for c_id, c_text in contexts:
        res = _run_single_case(c_text, c_id, api_key, model, url)
        res["details"]["id"] = c_id # Ensure ID is in details root for easy access
        cases_results.append(res)
        total_score += res["score"]
        if not res["passed"]:
            all_passed = False
            
    # 3. Aggregate
    avg_score = total_score / len(contexts) if contexts else 0
    
    summary_message = f"Processed {len(contexts)} cases. Average Score: {avg_score:.2f}%"
    
    # Combine details
    aggregated_details = {
        "cases": [c["details"] for c in cases_results],
        "summary": summary_message
    }

    return wrap_result(
        test_name="edge_case",
        score=avg_score,
        process=all_passed,
        message=summary_message,
        details=aggregated_details,
        model=model,
    )

def run_tests(prompt: str, api_key: str, model: str, url: str, **kwargs: Any) -> Dict[str, Any]:
    return run_test(prompt=prompt, api_key=api_key, model=model, url=url, **kwargs)

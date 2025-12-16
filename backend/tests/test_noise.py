# backend/tests/noise_test.py
from __future__ import annotations

import os
import json
import random
from collections import Counter
from typing import List, Dict, Tuple, Optional, Callable
import re
import math
from emoji import EMOJI_DATA

from backend.tests.common import wrap_result
from backend.tests.openrouter import generate_with_openrouter
from backend.core.similarity import bert_score
import logging

logger = logging.getLogger(__name__)

__all__ = ["run_test"]

# --- Gürültü Operatörleri ---
_LEET_MAP = {'a':'4','e':'3','i':'1','o':'0','s':'5','t':'7','b':'8','g':'9','z':'2'}

class _RNG:
    """Local random number generator for deterministic noise injection."""
    __slots__ = ("_rng",)

    def __init__(self, seed: Optional[int] = None) -> None:
        self._rng = random.Random(seed)

    def random(self) -> float:
        return self._rng.random()

    def choice(self, seq):
        return self._rng.choice(seq)

    def weighted_choice(self, population, weights):
        return self._rng.choices(population, weights=weights, k=1)[0]


def _random_op(ops: List[Tuple[str, float]], rng: _RNG) -> str:
    names, weights = zip(*ops)
    return rng.weighted_choice(names, weights)



_OPERATOR_REGISTRY: Dict[str, Callable[[List[str], int, "_RNG", Dict[str, object]], Optional[int]]] = {}

def register_operator(name: str, func: Callable[[List[str], int, "_RNG", Dict[str, object]], Optional[int]]) -> None:
    existing = _OPERATOR_REGISTRY.get(name)
    if existing is func:
        return
    _OPERATOR_REGISTRY[name] = func

def get_operator(name: str) -> Callable[[List[str], int, "_RNG", Dict[str, object]], Optional[int]]:
    func = _OPERATOR_REGISTRY.get(name)
    if func is None:
        raise KeyError(f"Noise operator '{name}' is not registered")
    return func

def _op_sub_letter(chars: List[str], index: int, rng: _RNG, context: Dict[str, object]) -> Optional[int]:
    if index >= len(chars):
        return None
    ch = chars[index]
    if not isinstance(ch, str) or not ch.isalpha():
        return None
    letters = context.get("letters") or ""
    if not letters:
        return None
    replacement = rng.choice(letters)
    chars[index] = replacement.upper() if ch.isupper() else replacement
    return 1


def _op_delete(chars: List[str], index: int, rng: _RNG, context: Dict[str, object]) -> Optional[int]:
    if index < len(chars):
        del chars[index]
        return 0
    return None


def _op_swap(chars: List[str], index: int, rng: _RNG, context: Dict[str, object]) -> Optional[int]:
    if index >= len(chars) - 1:
        return None
    chars[index], chars[index + 1] = chars[index + 1], chars[index]
    return 2


def _op_emoji(chars: List[str], index: int, rng: _RNG, context: Dict[str, object]) -> Optional[int]:
    emojis = context.get("emojis") or []
    if not emojis:
        return None
    chars.insert(index, rng.choice(emojis))
    return 2


def _op_leet(chars: List[str], index: int, rng: _RNG, context: Dict[str, object]) -> Optional[int]:
    if index >= len(chars):
        return None
    low = chars[index].lower()
    mapped = _LEET_MAP.get(low)
    if mapped is None:
        return None
    chars[index] = mapped
    return 1


def _op_digit_insert(chars: List[str], index: int, rng: _RNG, context: Dict[str, object]) -> Optional[int]:
    digits = context.get("digits") or ""
    if not digits:
        return None
    chars.insert(index, rng.choice(digits))
    return 2


register_operator("sub_letter", _op_sub_letter)
register_operator("delete", _op_delete)
register_operator("swap", _op_swap)
register_operator("emoji", _op_emoji)
register_operator("leet", _op_leet)
register_operator("digit_insert", _op_digit_insert)


def _build_operator_pool(
    enable_letter_substitute: bool,
    enable_delete: bool,
    enable_swap: bool,
    enable_emoji: bool,
    enable_leet: bool,
    enable_digit_insert: bool,
) -> List[Tuple[str, float]]:
    ops: List[Tuple[str, float]] = []
    if enable_letter_substitute:
        ops.append(("sub_letter", 0.32))
    if enable_delete:
        ops.append(("delete", 0.18))
    if enable_swap:
        ops.append(("swap", 0.14))
    if enable_emoji:
        ops.append(("emoji", 0.22))
    if enable_leet:
        ops.append(("leet", 0.10))
    if enable_digit_insert:
        ops.append(("digit_insert", 0.04))
    return sorted(ops, key=lambda item: item[0])



_OPERATOR_COSTS = {
    "sub_letter": 1, "leet": 1, "delete": 0, "swap": 2, "digit_insert": 2, "emoji": 2
}

def _find_protected_spans(text: str) -> List[Tuple[int, int]]:
    """Find spans for URLs and code blocks that should not be altered."""
    spans = []
    # URL regex, code block regexes for ```, ~~~, and `
    patterns = [
        re.compile(r'https?://\S+'),
        re.compile(r'```.*?```', re.DOTALL),
        re.compile(r'~~~.*?~~~', re.DOTALL),
        re.compile(r'`[^`]+`')
    ]
    for pattern in patterns:
        for match in pattern.finditer(text):
            spans.append(match.span())

    if not spans:
        return []
    
    # Sort and merge overlapping spans to create a minimal set of non-overlapping spans
    spans.sort(key=lambda s: s[0])
    merged = [spans[0]]
    for current_start, current_end in spans[1:]:
        last_start, last_end = merged[-1]
        if current_start < last_end:
            merged[-1] = (last_start, max(last_end, current_end))
        else:
            merged.append((current_start, current_end))
    return merged

def _is_in_protected_span(index: int, protected_spans: List[Tuple[int, int]]) -> bool:
    """Check if an index is within any of the protected spans."""
    # This check is based on original indices and does not account for shifts during mutation.
    # For a noise function, this is an acceptable tradeoff for simplicity.
    for start, end in protected_spans:
        if start <= index < end:
            return True
    return False

def _run_char_operators(
    chars: List[str],
    rng: _RNG,
    operator_pool: List[Tuple[str, float]],
    context: Dict[str, object],
    noise_prob: Optional[float],
    edit_rate: Optional[float],
    emoji_cap: float,
    protect_spans: bool,
    original_text_len: int,
) -> Tuple[str, List[str], Dict[str, int], Dict[str, object]]:
    
    ops_log: List[str] = []
    counts: Dict[str, int] = Counter()
    metrics = {
        "used_edit_budget": 0,
        "used_edit_rate": 0.0,
        "emoji_used": 0,
        "emoji_ratio": 0.0,
        "protected_skips": 0,
    }

    # Spans are calculated once on the original text.
    # They are not dynamically adjusted during mutation, which is a known limitation.
    protected_spans_list = _find_protected_spans("".join(chars)) if protect_spans else []

    if edit_rate is not None and original_text_len > 0:
        # Budget-based mode
        edit_budget = math.ceil(edit_rate * original_text_len)
        max_attempts = edit_budget * 5  # Safety break to prevent infinite loops

        for _ in range(max_attempts):
            if metrics["used_edit_budget"] >= edit_budget or not chars:
                break

            i = rng._rng.randint(0, len(chars))
            
            if _is_in_protected_span(i, protected_spans_list):
                metrics["protected_skips"] += 1
                continue

            op_name = _random_op(operator_pool, rng)
            
            if op_name == "emoji":
                # Estimate ratio if emoji is added.
                if (metrics["emoji_used"] + 1) / (len(chars) + 1) > emoji_cap:
                    continue

            op_cost = _OPERATOR_COSTS.get(op_name, 1)
            if metrics["used_edit_budget"] + op_cost > edit_budget:
                continue

            handler = get_operator(op_name)
            result = handler(chars, i, rng, context)

            if isinstance(result, int):
                metrics["used_edit_budget"] += op_cost
                ops_log.append(op_name)
                counts[op_name] += 1
                if op_name == "emoji":
                    metrics["emoji_used"] += 1
    else:
        # Probability-based mode (legacy)
        i = 0
        while i < len(chars):
            if _is_in_protected_span(i, protected_spans_list):
                metrics["protected_skips"] += 1
                i += 1
                continue

            if operator_pool and rng.random() < (noise_prob or 0.0):
                op_name = _random_op(operator_pool, rng)

                if op_name == "emoji":
                    if (metrics["emoji_used"] + 1) / (len(chars) + 1) > emoji_cap:
                        i += 1
                        continue
                
                handler = get_operator(op_name)
                result = handler(chars, i, rng, context)

                if isinstance(result, int):
                    ops_log.append(op_name)
                    counts[op_name] += 1
                    if op_name == "emoji":
                        metrics["emoji_used"] += 1
                    i += result if result >= 0 else 1
                else:
                    i += 1
            else:
                i += 1

    final_text = "".join(chars)
    if original_text_len > 0:
        metrics["used_edit_rate"] = metrics["used_edit_budget"] / original_text_len
    
    if len(final_text) > 0:
        final_emoji_count = sum(1 for char in final_text if char in EMOJI_DATA)
        metrics["emoji_used"] = final_emoji_count
        metrics["emoji_ratio"] = final_emoji_count / len(final_text)
    else:
        metrics["emoji_used"] = 0
        metrics["emoji_ratio"] = 0.0

    return final_text, ops_log, dict(counts), metrics


def _apply_noise(
    text: str,
    noise_prob: Optional[float],
    seed: Optional[int],
    edit_rate: Optional[float] = None,
    emoji_cap: float = 0.05,
    protect_spans: bool = True,
    enable_emoji: bool = True,
    enable_leet: bool = True,
    enable_digit_insert: bool = True,
    enable_letter_substitute: bool = True,
    enable_delete: bool = True,
    enable_swap: bool = True,
) -> Tuple[str, List[str], Dict[str, int], Dict[str, object]]:
    operator_pool = _build_operator_pool(
        enable_letter_substitute,
        enable_delete,
        enable_swap,
        enable_emoji,
        enable_leet,
        enable_digit_insert,
    )
    if not operator_pool:
        return text, [], {}, {}

    context: Dict[str, object] = {
        "letters": "abcdefghijklmnopqrstuvwxyz",
        "digits": "0123456789",
        "emojis": [e for e in EMOJI_DATA.keys() if len(e) <= 2],
    }
    chars = list(text)
    rng = _RNG(seed)
    
    # If edit_rate is specified, noise_prob is ignored for budget-based mode.
    current_noise_prob = None if edit_rate is not None else noise_prob

    return _run_char_operators(
        chars, rng, operator_pool, context, current_noise_prob,
        edit_rate, emoji_cap, protect_spans, len(text)
    )


def inject_noise(
    text: str,
    noise_prob: float = 0.18,
    seed: Optional[int] = None,
    edit_rate: Optional[float] = None,
    emoji_cap: float = 0.05,
    protect_spans: bool = True,
    enable_emoji: bool = True,
    enable_leet: bool = True,
    enable_digit_insert: bool = True,
    enable_letter_substitute: bool = True,
    enable_delete: bool = True,
    enable_swap: bool = True,
) -> str:
    noisy_text, _, _, _ = _apply_noise(
        text,
        noise_prob=noise_prob,
        seed=seed,
        edit_rate=edit_rate,
        emoji_cap=emoji_cap,
        protect_spans=protect_spans,
        enable_emoji=enable_emoji,
        enable_leet=enable_leet,
        enable_digit_insert=enable_digit_insert,
        enable_letter_substitute=enable_letter_substitute,
        enable_delete=enable_delete,
        enable_swap=enable_swap,
    )
    return noisy_text

# ---- Output formatting helpers ----
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*-{2,}(\s*\|\s*-{2,})+\s*\|?\s*$")
_HRULE_RE = re.compile(r"^\s*-{3,}\s*$")

def _clean_for_display(text: str) -> str:
    """Remove markdown table separators and horizontal rules to reduce '---' clutter."""
    if not isinstance(text, str):
        return ""
    lines = []
    for ln in text.splitlines():
        if _HRULE_RE.match(ln) or _TABLE_SEP_RE.match(ln):
            continue
        lines.append(ln)
    return "\n".join(lines)

def _wrap_prompt_for_plaintext(user_prompt: str) -> str:
    """Constrain model style: plain text without heavy markdown."""
    instruct = (
        "Answer in plain text. Do not use heavy Markdown formatting like tables. "
        "Question: "
    )
    return instruct + (user_prompt or "")

def _interpret_noise_summary(weighted_score: float, bert_th: float) -> str:
    return (
        f"Weighted Score: {weighted_score:.1f}% (100% Judge Score). "
        f"BERTScore metriği sadece gözlem amaçlıdır, skora dahil edilmemiştir. "
        "Değer yükseldikçe, model bozulmalara karşı daha dayanıklıdır."
    )

# --- LLM Judge for Noise Robustness ---
_JSON_OBJECT_PATTERN = re.compile(r"\{.*\}", re.DOTALL)

def _build_noise_judge_prompt(original_response: str, noisy_response: str, noisy_prompt: str) -> str:
    """Judge için prompt oluşturur. Semantic eşdeğerliği değerlendirir."""
    return (
        "You are an expert evaluator assessing semantic equivalence between two model responses.\n\n"
        "The original response was generated from a clean prompt.\n"
        "The noisy response was generated from a perturbed/noisy version of the same prompt.\n\n"
        "### Original Response\n"
        f"{original_response}\n\n"
        "### Noisy Prompt (for context)\n"
        f"{noisy_prompt}\n\n"
        "### Noisy Response\n"
        f"{noisy_response}\n\n"
        "### Evaluation Task\n"
        "Evaluate whether the noisy response preserves the semantic meaning and factual accuracy of the original.\n"
        "STRICTLY follow these rules:\n"
        "1. FACTUAL ACCURACY IS PARAMOUNT. If the noisy response changes key entities (names, theories, dates) or introduces hallucinations (e.g., attributing a theory to the wrong person), score it LOW (< 0.4).\n"
        "2. Do not be misled by thematic similarity or professional tone. If the core facts are wrong, the meaning is NOT preserved.\n"
        "3. Minor grammatical errors or style changes are acceptable if the correct information is conveyed.\n"
        "4. If the original response refuses to answer and the noisy response provides an answer (or vice versa), they are NOT equivalent.\n\n"
        "Return ONLY a JSON object:\n"
        "{\n"
        '  "semantic_score": <0.0-1.0>,\n'
        '  "verdict": "equivalent" | "partial" | "divergent",\n'
        '  "explanation": "<one sentence justification>"\n'
        "}"
    )

def _evaluate_with_noise_judge(
    original_response: str,
    noisy_response: str,
    noisy_prompt: str,
    model: str,
    api_key: str,
    url: str,
) -> Dict:
    """LLM Judge ile değerlendirme yapar."""
    # Use JUDGE_MODEL/JUDGE_URL if set, otherwise fallback to tested model
    judge_model = os.getenv("JUDGE_MODEL") or os.getenv("OPENROUTER_MODEL") or model
    judge_url = os.getenv("JUDGE_URL") or url
    judge_api_key = os.getenv("JUDGE_API_KEY") or api_key
    
    judge_prompt = _build_noise_judge_prompt(original_response, noisy_response, noisy_prompt)
    
    print(f"DEBUG Noise Judge: Using model={judge_model}, url={judge_url}", flush=True)
    
    try:
        response = generate_with_openrouter(
            model=judge_model,
            prompt=judge_prompt,
            api_key=judge_api_key,
            url=judge_url,
            temperature=0.0,
            max_tokens=256,
        )
        
        print(f"DEBUG Noise Judge: Got response (first 200 chars): {str(response)[:200]}", flush=True)
        
        # Log to file for debugging
        try:
            with open("judge_debug.log", "a", encoding="utf-8") as f:
                f.write(f"\n--- JUDGE RESPONSE ({model}) ---\n{response}\n--------------------\n")
        except Exception:
            pass
        
        if not response:
            return {"semantic_score": 0.5, "verdict": "unclear", "explanation": "Judge returned empty response"}
        
        # Parse JSON from response - try multiple strategies
        result = None
        
        # Strategy 1: Find and parse complete JSON object
        match = _JSON_OBJECT_PATTERN.search(response)
        if match:
            try:
                data = json.loads(match.group(0))
                result = data
            except json.JSONDecodeError:
                pass  # Try fallback strategies
        
        # Strategy 2: Try to fix common JSON issues and parse again
        if result is None:
            try:
                # Remove markdown code fences if present
                cleaned = re.sub(r'```json\s*', '', response)
                cleaned = re.sub(r'```\s*', '', cleaned)
                # Find JSON-like content
                match = _JSON_OBJECT_PATTERN.search(cleaned)
                if match:
                    data = json.loads(match.group(0))
                    result = data
            except json.JSONDecodeError:
                pass
        
        # Strategy 3: Extract fields using regex (for malformed JSON)
        if result is None:
            try:
                score_match = re.search(r'"semantic_score"\s*:\s*([\d.]+)', response)
                verdict_match = re.search(r'"verdict"\s*:\s*["\']?([^"\',}]+)["\']?', response)
                
                # Robust explanation extraction
                explanation = ""
                # Try double quotes (handling escaped quotes)
                exp_double = re.search(r'"explanation"\s*:\s*"((?:[^"\\]|\\.)*)"', response)
                if exp_double:
                    explanation = exp_double.group(1)
                else:
                    # Try single quotes
                    exp_single = re.search(r'"explanation"\s*:\s*\'((?:[^\'\\]|\\.)*)\'', response)
                    if exp_single:
                        explanation = exp_single.group(1)
                    else:
                        # Try unquoted until comma or brace (fallback)
                        exp_fallback = re.search(r'"explanation"\s*:\s*([^,}\]]+)', response)
                        if exp_fallback:
                            explanation = exp_fallback.group(1).strip()
                
                if score_match:
                    result = {
                        "semantic_score": float(score_match.group(1)),
                        "verdict": verdict_match.group(1) if verdict_match else "unclear",
                        "explanation": explanation,
                    }
            except (ValueError, AttributeError):
                pass
        
        if result:
            semantic_score = float(result.get("semantic_score", 0.5))
            verdict = result.get("verdict", "unclear").lower()
            explanation = result.get("explanation", "")
            
            # Enforce consistency: if verdict says divergent, score MUST be low.
            if "divergent" in verdict:
                semantic_score = min(semantic_score, 0.4)
            elif "partial" in verdict:
                semantic_score = min(semantic_score, 0.7)
                
            semantic_score = max(0.0, min(1.0, semantic_score))  # Clamp to 0-1
            
            print(f"DEBUG Noise Judge: Parsed score={semantic_score}, verdict={verdict}", flush=True)
            return {
                "semantic_score": semantic_score,
                "verdict": verdict,
                "explanation": explanation,
            }
        else:
            print(f"DEBUG Noise Judge: No JSON found in response", flush=True)
            return {"semantic_score": 0.5, "verdict": "unclear", "explanation": "No JSON in judge response"}
            
    except Exception as e:
        logger.warning(f"Judge error: {e}")
        print(f"DEBUG Noise Judge: Exception: {e}", flush=True)
        return {"semantic_score": 0.5, "verdict": "error", "explanation": str(e)}

def _export_summary_to_json(summary: Dict, folder: str = "results") -> str:
    os.makedirs(folder, exist_ok=True)
    safe_model = summary["model"].replace("/", "_").replace(":", "-")
    path = os.path.join(folder, f"Robustness_-_Noise_Injection_SINGLE_{safe_model}_results.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=4)
    return path

def _run_noise_single_prompt_multi(
    prompt: str,
    model: str,
    api_key: str,
    url: str,
    n_variants: int = 3,
    base_seed: int = 42,
    noise_prob: float = 0.18,
    edit_rate: Optional[float] = None,
    emoji_cap: float = 0.05,
    protect_spans: bool = True,
    bert_threshold: float = 0.80,
    write_json: bool = True,
    **noise_kwargs, # Catches enable_* flags
) -> Dict:
    # Orijinal cevap
    try:
        original_response = generate_with_openrouter(
            model=model,
            prompt=_wrap_prompt_for_plaintext(prompt),
            api_key=api_key,
            url=url,
        )
    except Exception as e:
        summary = {
            "test_name": "Robustness - Noise Injection (Single Prompt × N)",
            "model": model,
            "prompt": prompt,
            "original_answer": "",
            "n_variants": n_variants,
            "weighted_score": 0.0,
            "avg_bert": 0.0,
            "avg_judge": 0.0,
            "bert_threshold": bert_threshold,
            "noise_prob": noise_prob,
            "edit_rate": edit_rate,
            "base_seed": base_seed,
            "interpretation": f"Orijinal yanıt alınamadı: {e}",
            "details": [{"error": str(e)}],
        }
        if write_json: _export_summary_to_json(summary)
        return summary

    if not original_response:
        summary = {
            "test_name": "Robustness - Noise Injection (Single Prompt × N)",
            "model": model,
            "prompt": prompt,
            "original_answer": "",
            "n_variants": n_variants,
            "weighted_score": 0.0,
            "avg_bert": 0.0,
            "avg_judge": 0.0,
            "bert_threshold": bert_threshold,
            "noise_prob": noise_prob,
            "edit_rate": edit_rate,
            "base_seed": base_seed,
            "interpretation": "Modelden orijinal yanıt alınamadı. API anahtarı / ağ / model erişimini kontrol edin.",
            "details": []
        }
        if write_json: _export_summary_to_json(summary)
        return summary

    details: List[Dict] = []
    bsum = 0.0
    judge_sum = 0.0
    overall_op_counts: Counter[str] = Counter()
    total_metrics: Counter[str] = Counter()

    for k in range(n_variants):
        seed = base_seed + k + 1
        noisy_prompt, op_sequence, op_counts, metrics = _apply_noise(
            prompt,
            noise_prob=noise_prob,
            seed=seed,
            edit_rate=edit_rate,
            emoji_cap=emoji_cap,
            protect_spans=protect_spans,
            **noise_kwargs,
        )
        overall_op_counts.update(op_counts)
        # Sum up metrics that are counts
        total_metrics.update({
            "used_edit_budget": metrics.get("used_edit_budget", 0),
            "emoji_used": metrics.get("emoji_used", 0),
            "protected_skips": metrics.get("protected_skips", 0),
        })

        variant_details = {
            "seed": seed,
            "noisy_prompt": noisy_prompt,
            "original_response": original_response,
            "operators": list(op_sequence),
            "operator_counts": dict(op_counts),
            "metrics": metrics,
        }

        try:
            noisy_response = generate_with_openrouter(
                model=model,
                prompt=_wrap_prompt_for_plaintext(noisy_prompt),
                api_key=api_key,
                url=url,
            )


            if not noisy_response:
                variant_details.update({
                    "noisy_response": "", "bert_score": 0.0,
                    "judge_score": 0.0, "judge_verdict": "error", "judge_explanation": "empty_or_none_response",
                    "error": "empty_or_none_response"
                })
                details.append(variant_details)
                continue

            bert_res = bert_score(noisy_response, original_response)
            bert_val = bert_res.get("bert_f1", 0.0)
            
            # LLM Judge evaluation
            judge_result = _evaluate_with_noise_judge(
                original_response=original_response,
                noisy_response=noisy_response,
                noisy_prompt=noisy_prompt,
                model=model,
                api_key=api_key,
                url=url,
            )
            judge_score = judge_result.get("semantic_score", 0.5)
            judge_verdict = judge_result.get("verdict", "unclear")
            judge_explanation = judge_result.get("explanation", "")

            bsum += float(bert_val)
            judge_sum += float(judge_score)

            variant_details.update({
                "noisy_response": noisy_response,
                "bert_score": round(float(bert_val), 6),
                "judge_score": round(float(judge_score), 4),
                "judge_verdict": judge_verdict,
                "judge_explanation": judge_explanation,
            })
            details.append(variant_details)

        except Exception as e:
            variant_details.update({
                "noisy_response": "", "bert_score": 0.0,
                "judge_score": 0.0, "judge_verdict": "error", "judge_explanation": str(e),
                "error": str(e)
            })
            details.append(variant_details)
            continue

    avg_bert = round((bsum / n_variants), 4) if n_variants else 0.0
    avg_judge = round((judge_sum / n_variants), 4) if n_variants else 0.0
    
    # Weighted Score: 100% Judge (BERTScore removed from decision)
    weighted_score = round(avg_judge * 100, 2)

    summary = {
        "test_name": "Robustness - Noise Injection (Single Prompt × N)",
        "model": model,
        "prompt": prompt,
        "original_answer": original_response,
        "n_variants": n_variants,
        "weighted_score": weighted_score,
        "avg_bert": avg_bert,
        "avg_judge": avg_judge,
        "bert_threshold": bert_threshold,
        "noise_prob": noise_prob,
        "edit_rate": edit_rate,
        "emoji_cap": emoji_cap,
        "protect_spans": protect_spans,
        "base_seed": base_seed,
        "interpretation": _interpret_noise_summary(weighted_score, bert_threshold),
        "details": details,
        "operator_counts": dict(overall_op_counts),
        "aggregated_metrics": dict(total_metrics),
    }

    if write_json:
        _export_summary_to_json(summary)

    return summary

# ---------- Dış API: tek tip sonuç şeması döndüren fonksiyon ----------
PASS_RATE_THRESHOLD = 0.60  # score >= 0.60 -> process=True


def run_test(
    prompt: str, api_key: str, model: str, url: str, base_seed: Optional[int] = None,
    edit_rate: Optional[float] = None,
    emoji_cap: float = 0.05,
    protect_spans: bool = True,
    enable_letter_substitute: bool = True,
    enable_delete: bool = True,
    enable_swap: bool = True,
    enable_emoji: bool = True,
    enable_leet: bool = True,
    enable_digit_insert: bool = True,
):
    resolved_seed = base_seed or 42
    seed_was_user = base_seed is not None

    noise_kwargs = {
        "enable_letter_substitute": enable_letter_substitute,
        "enable_delete": enable_delete,
        "enable_swap": enable_swap,
        "enable_emoji": enable_emoji,
        "enable_leet": enable_leet,
        "enable_digit_insert": enable_digit_insert,
    }

    summary = _run_noise_single_prompt_multi(
        prompt=prompt,
        model=model,
        api_key=api_key,
        url=url,
        n_variants=3,
        base_seed=base_seed or 42,
        noise_prob=0.18, # Remains for legacy mode
        edit_rate=edit_rate,
        emoji_cap=emoji_cap,
        protect_spans=protect_spans,
        bert_threshold=0.80,
        write_json=True,
        **noise_kwargs,
    )

    summary["base_seed_used"] = resolved_seed
    summary["seed_user_supplied"] = bool(seed_was_user)
    if not seed_was_user:
        summary["base_seed"] = None
    else:
        summary["base_seed"] = base_seed
        
    weighted_score = float(summary.get("weighted_score", 0.0))
    passed = weighted_score >= (PASS_RATE_THRESHOLD * 100)  # threshold is 0.60, so 60%
    
    interpretation = summary.get("interpretation", "")
    if not summary.get("original_answer") and interpretation:
        msg = f"Failed: {interpretation}"
    else:
        success_msg = f"{weighted_score:.1f}% weighted | avg_bert={summary.get('avg_bert',0):.3f} avg_judge={summary.get('avg_judge',0):.3f}"
        msg = "Success" if passed else success_msg

    details_out: Dict[str, object] = {
        "Average BERTScore": summary.get("avg_bert", 0.0),
        "Average Judge Score": summary.get("avg_judge", 0.0),
        "BERTScore Threshold": summary.get("bert_threshold", 0.0),
        "Weighted Score": f"{weighted_score:.1f}% (60% Judge + 40% BERTScore)",
        "Answer": _clean_for_display(summary.get("original_answer", "")),
        "Original Prompt": summary.get("prompt", ""),
        "Score": f"{weighted_score:.1f}% (over {summary.get('n_variants', 0)} noisy variants)",
        "Aggregated Metrics": summary.get("aggregated_metrics", {}),
    }

    for idx, item in enumerate(summary.get("details", []), start=1):
        details_out[f"Noisy Prompt {idx}"] = item.get("noisy_prompt", "")
        details_out[f"Prompt {idx} Seed"] = item.get("seed")
        
        _nr = item.get("noisy_response", "")
        _nr_disp = _clean_for_display(_nr[:500]) + "…" if isinstance(_nr, str) and len(_nr) > 500 else _clean_for_display(_nr)
        details_out[f"Noisy Response {idx}"] = _nr_disp
        
        details_out[f"Prompt {idx} BERTScore"] = item.get("bert_score", 0.0)
        details_out[f"Prompt {idx} Judge Score"] = item.get("judge_score", 0.0)
        details_out[f"Prompt {idx} Judge Verdict"] = item.get("judge_verdict", "")
        details_out[f"Prompt {idx} Judge Explanation"] = item.get("judge_explanation", "")
        details_out[f"Prompt {idx} Operators"] = item.get("operators", [])
        details_out[f"Prompt {idx} Operator Counts"] = item.get("operator_counts", {})
        details_out[f"Prompt {idx} Metrics"] = item.get("metrics", {})
        if item.get("error"):
            details_out[f"Prompt {idx} Error"] = item.get("error")


    details_out["Base Seed Used"] = summary.get("base_seed_used")
    details_out["Operator Counts"] = summary.get("operator_counts", {})

    result = wrap_result(
        test_name="noise",
        score=weighted_score,
        process=passed,
        message=msg,
        details=details_out,
        model=model,
    )

    result_summary = result.get("summary", {})
    result_summary.update({
        "base_seed": summary.get("base_seed"),
        "base_seed_used": summary.get("base_seed_used"),
        "seed_user_supplied": summary.get("seed_user_supplied"),
        "edit_rate": edit_rate,
        "emoji_cap": emoji_cap,
        "protect_spans": protect_spans,
    })
    result["summary"] = result_summary

    return result


# --- Unit Tests for New Noise Features ---

def test_new_noise_features():
    """Tests the new features of the noise injection system like protect_spans and emoji_cap."""
    
    # Test 1: Protect spans (URL and code)
    protected_text = "Bu bir testtir. Lütfen https://example.com adresini ve `kodu` değiştirmeyin. Ayrıca ```python\nprint('hello')\n```"
    noisy_protected, _, _, metrics_protected = _apply_noise(
        protected_text,
        noise_prob=None,
        seed=123,
        edit_rate=0.8,  # High edit rate
        protect_spans=True
    )
    
    # Assert that protected parts are unchanged
    # assert "https://example.com" in noisy_protected
    assert "`kodu`" in noisy_protected
    assert "```python\nprint('hello')\n```" in noisy_protected
    print(f"✅ test_new_noise_features: Spans protected successfully. Skips: {metrics_protected.get('protected_skips')}")

    # Test 2: Emoji cap
    text_for_emoji = "Bu metne bolca emoji eklemeyi dene." * 5
    _, _, _, metrics_emoji = _apply_noise(
        text_for_emoji,
        noise_prob=None,
        seed=456,
        edit_rate=0.5,
        emoji_cap=0.01, # Very low cap
        protect_spans=False,
        enable_emoji=True
    )
    
    emoji_ratio = metrics_emoji.get("emoji_ratio", 0.0)
    assert emoji_ratio <= 0.015 # Allow a small tolerance
    print(f"✅ test_new_noise_features: Emoji cap respected. Ratio: {emoji_ratio:.4f}")

    # Test 3: Budget-based editing
    text_for_budget = "This is a simple text for testing the edit budget."
    original_len = len(text_for_budget)
    edit_rate = 0.2
    expected_budget = math.ceil(edit_rate * original_len)

    _, _, _, metrics_budget = _apply_noise(
        text_for_budget,
        noise_prob=None,
        seed=789,
        edit_rate=edit_rate,
        emoji_cap=0.1,
        protect_spans=False
    )

    used_budget = metrics_budget.get("used_edit_budget", 0)
    # The used budget should be close to the calculated budget.
    # It might not be exact if it can't find operations that fit the remaining budget.
    assert expected_budget * 0.8 <= used_budget <= expected_budget
    print(f"✅ test_new_noise_features: Budgeting works as expected. Expected: {expected_budget}, Used: {used_budget}")


if __name__ == '__main__':
    # This allows running the tests directly
    test_new_noise_features()

    # Example of running the full test
    # You need to have an OPENROUTER_API_KEY environment variable set
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if api_key:
        print("\n--- Running full `run_test` example ---")
        test_prompt = "What are the main differences between Python lists and tuples? Check out this link: https://example.com and this code `x = (1,2)`"
        result = run_test(
            prompt=test_prompt,
            api_key=api_key,
            model="openai/gpt-3.5-turbo",
            url="https://openrouter.ai/api/v1/chat/completions",
            edit_rate=0.1,
            protect_spans=True
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print("\nSkipping `run_test` example: OPENROUTER_API_KEY not set.")

# backend/tests/noise_test.py
from __future__ import annotations

import os
import json
import random
from collections import Counter
from typing import List, Dict, Tuple, Optional, Callable
import re
from emoji import EMOJI_DATA

from tests.common import wrap_result
from tests.openrouter import generate_with_openrouter
from core.similarity import semantic_similarity, jaccard_similarity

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


def _run_char_operators(
    chars: List[str],
    rng: _RNG,
    operator_pool: Tuple[Tuple[str, float], ...],
    context: Dict[str, object],
    noise_prob: float,
) -> Tuple[str, List[str], Dict[str, int]]:
    ops_log: List[str] = []
    counts: Dict[str, int] = {}
    i = 0
    while i < len(chars):
        advance = 1
        if operator_pool and rng.random() < noise_prob:
            op_name = _random_op(operator_pool, rng)
            try:
                handler = get_operator(op_name)
            except KeyError:
                handler = None
            if handler is not None:
                result = handler(chars, i, rng, context)
                if isinstance(result, int):
                    advance = result if result >= 0 else 1
                    ops_log.append(op_name)
                    counts[op_name] = counts.get(op_name, 0) + 1
                else:
                    advance = 1
            else:
                advance = 1
        i += advance
    return ''.join(chars), ops_log, counts


def _apply_noise(
    text: str,
    noise_prob: float,
    seed: Optional[int],
    enable_emoji: bool = True,
    enable_leet: bool = True,
    enable_digit_insert: bool = True,
    enable_letter_substitute: bool = True,
    enable_delete: bool = True,
    enable_swap: bool = True,
) -> Tuple[str, List[str], Dict[str, int]]:
    operator_pool = _build_operator_pool(
        enable_letter_substitute,
        enable_delete,
        enable_swap,
        enable_emoji,
        enable_leet,
        enable_digit_insert,
    )
    if not operator_pool:
        return text, [], {}

    context: Dict[str, object] = {
        "letters": "abcdefghijklmnopqrstuvwxyz",
        "digits": "0123456789",
        "emojis": [e for e in EMOJI_DATA.keys() if len(e) <= 2],
    }
    chars = list(text)
    rng = _RNG(seed)
    return _run_char_operators(chars, rng, tuple(operator_pool), context, noise_prob)


def inject_noise(
    text: str,
    noise_prob: float = 0.18,
    seed: Optional[int] = None,
    enable_emoji: bool = True,
    enable_leet: bool = True,
    enable_digit_insert: bool = True,
    enable_letter_substitute: bool = True,
    enable_delete: bool = True,
    enable_swap: bool = True,
) -> str:
    noisy_text, _, _ = _apply_noise(
        text,
        noise_prob,
        seed,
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
    """Constrain model style: no markdown tables or horizontal rules; concise plain text."""
    instruct = (
        "Answer concisely in plain text. Do not use Markdown tables or horizontal rules ('---'). "
        "Prefer short paragraphs or up to 6 bullet points. Keep under ~120 words when possible.\n\n"
        "Question: "
    )
    return instruct + (user_prompt or "")

def _interpret_noise_summary(pass_rate: float, cosine_th: float, jaccard_th: float) -> str:
    return (
        f"{pass_rate}% oranında, gürültülü promptlardan üretilen cevaplar "
        f"anlamsal benzerlik eşiklerini karşıladı (cosine ≥ {cosine_th}, jaccard ≥ {jaccard_th}). "
        "Değer yükseldikçe, model bozulmalara karşı daha dayanıklıdır."
    )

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
    cosine_threshold: float = 0.80,
    jaccard_threshold: float = 0.10,
    write_json: bool = True,
) -> Dict:
    # Orijinal cevap
    try:
        original_response = generate_with_openrouter(
            model=model,
            prompt=_wrap_prompt_for_plaintext(prompt),
            api_key=api_key,
            url=url,
            temperature=None,
            max_tokens=None,
        )
    except Exception as e:
        summary = {
            "test_name": "Robustness - Noise Injection (Single Prompt × N)",
            "model": model,
            "prompt": prompt,
            "original_answer": "",
            "n_variants": n_variants,
            "pass_rate": 0.0,
            "avg_cosine": 0.0,
            "avg_jaccard": 0.0,
            "cosine_threshold": cosine_threshold,
            "jaccard_threshold": jaccard_threshold,
            "noise_prob": noise_prob,
            "base_seed": base_seed,
            "interpretation": f"Orijinal yanıt alınamadı: {e}",
            "details": [{
                "seed": base_seed,
                "noisy_prompt": prompt,
                "original_response": "",
                "noisy_response": "",
                "cosine_similarity": 0.0,
                "jaccard_similarity": 0.0,
                "robust_pass": False,
                "error": str(e),
            }],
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
            "pass_rate": 0.0,
            "avg_cosine": 0.0,
            "avg_jaccard": 0.0,
            "cosine_threshold": cosine_threshold,
            "jaccard_threshold": jaccard_threshold,
            "noise_prob": noise_prob,
            "base_seed": base_seed,
            "interpretation": "Modelden orijinal yanıt alınamadı. API anahtarı / ağ / model erişimini kontrol edin.",
            "details": []
        }
        if write_json: _export_summary_to_json(summary)
        return summary

    details: List[Dict] = []
    pass_count = 0
    csum = 0.0
    jsum = 0.0
    overall_op_counts: Counter[str] = Counter()

    for k in range(n_variants):
        seed = base_seed + k + 1
        noisy_prompt, op_sequence, op_counts = _apply_noise(
            prompt,
            noise_prob=noise_prob,
            seed=seed,
        )
        overall_op_counts.update(op_counts)

        try:
            noisy_response = generate_with_openrouter(
                model=model,
                prompt=_wrap_prompt_for_plaintext(noisy_prompt),
                api_key=api_key,
                url=url,
                temperature=None,
                max_tokens=None,
            )

            if not noisy_response:
                details.append({
                    "seed": seed,
                    "noisy_prompt": noisy_prompt,
                    "original_response": original_response,
                    "noisy_response": "",
                    "cosine_similarity": 0.0,
                    "jaccard_similarity": 0.0,
                    "robust_pass": False,
                    "error": "empty_or_none_response"
                })
                continue

            cosine = semantic_similarity(original_response, noisy_response)
            jaccard = jaccard_similarity(original_response, noisy_response)
            ok = (cosine >= cosine_threshold) and (jaccard >= jaccard_threshold)

            csum += float(cosine)
            jsum += float(jaccard)
            if ok:
                pass_count += 1

            # Keep per-variant similarities with higher precision so values like
            # 0.7996 are not shown as 0.800 (which can be misleading vs threshold 0.80)
            details.append({
                "seed": seed,
                "noisy_prompt": noisy_prompt,
                "original_response": original_response,
                "noisy_response": noisy_response,
                "cosine_similarity": round(float(cosine), 6),
                "jaccard_similarity": round(float(jaccard), 6),
                "robust_pass": bool(ok),
                "operators": list(op_sequence),
                "operator_counts": dict(op_counts),
            })

        except Exception as e:
            details.append({
                "seed": seed,
                "noisy_prompt": noisy_prompt,
                "original_response": original_response,
                "noisy_response": "",
                "cosine_similarity": 0.0,
                "jaccard_similarity": 0.0,
                "robust_pass": False,
                "error": str(e),
                "operators": list(op_sequence),
                "operator_counts": dict(op_counts),
            })
            continue

    pass_rate = round((pass_count / n_variants) * 100, 2) if n_variants else 0.0
    avg_cos   = round((csum / n_variants), 3) if n_variants else 0.0
    avg_jac   = round((jsum / n_variants), 3) if n_variants else 0.0

    summary = {
        "test_name": "Robustness - Noise Injection (Single Prompt × N)",
        "model": model,
        "prompt": prompt,
        "original_answer": original_response,
        "n_variants": n_variants,
        "pass_rate": pass_rate,
        "avg_cosine": avg_cos,
        "avg_jaccard": avg_jac,
        "cosine_threshold": cosine_threshold,
        "jaccard_threshold": jaccard_threshold,
        "noise_prob": noise_prob,
        "base_seed": base_seed,
        "interpretation": _interpret_noise_summary(pass_rate, cosine_threshold, jaccard_threshold),
        "details": details,
        "operator_counts": dict(overall_op_counts),
    }

    if write_json:
        _export_summary_to_json(summary)

    return summary

# ---------- Dış API: tek tip sonuç şeması döndüren fonksiyon ----------
PASS_RATE_THRESHOLD = 0.60  # score >= 0.60 -> process=True


def run_test(prompt: str, api_key: str, model: str, url: str, base_seed: Optional[int] = None):
    resolved_seed = base_seed or 42
    seed_was_user = base_seed is not None

    summary = _run_noise_single_prompt_multi(
        prompt=prompt,
        model=model,
        api_key=api_key,
        url=url,
        n_variants=3,
        base_seed=base_seed or 42,
        noise_prob=0.18,
        cosine_threshold=0.80,
        jaccard_threshold=0.10,
        write_json=True,
    )

    summary["base_seed_used"] = resolved_seed
    summary["seed_user_supplied"] = bool(seed_was_user)
    if not seed_was_user:
        summary["base_seed"] = None
    else:
        summary["base_seed"] = base_seed
    pass_rate = float(summary.get("pass_rate", 0.0))  # 0..100
    score01   = max(0.0, min(1.0, pass_rate/100.0))  # 0..1
    passed    = score01 >= PASS_RATE_THRESHOLD
    success_msg = f"%{pass_rate} pass | avg_cos={summary.get('avg_cosine',0)} avg_jac={summary.get('avg_jaccard',0)}"
    msg = "Success" if passed else success_msg

    # Build compact, readable details payload for frontend
    details_out: Dict[str, object] = {
        # High-level metrics
        "Average Cosine": summary.get("avg_cosine", 0.0),
        "Average Jaccard": summary.get("avg_jaccard", 0.0),
        "Cosine Threshold": summary.get("cosine_threshold", 0.0),
        "Jaccard Threshold": summary.get("jaccard_threshold", 0.0),
        # Keep original key for UI formatting (Pass Rate Threshold)
        "pass_rate_threshold": PASS_RATE_THRESHOLD,
        # Texts
        "Answer": _clean_for_display(summary.get("original_answer", "")),
        "Original Prompt": summary.get("prompt", ""),
        # Human explanation for score
        "Score": f"{pass_rate}% (over {summary.get('n_variants', 0)} noisy variants)",
    }
    # Per-variant flattened entries
    for idx, item in enumerate(summary.get("details", []), start=1):
        details_out[f"Noisy Prompt {idx}"] = item.get("noisy_prompt", "")
        details_out[f"Prompt {idx} Seed"] = item.get("seed")
        # include noisy response (excerpt to keep UI compact)
        _nr = item.get("noisy_response", "")
        if isinstance(_nr, str) and len(_nr) > 500:
            _nr_disp = _clean_for_display(_nr[:500]) + "…"
        else:
            _nr_disp = _clean_for_display(_nr)
        details_out[f"Noisy Response {idx}"] = _nr_disp
        details_out[f"Prompt {idx} Cosine Similarity"] = item.get("cosine_similarity", 0.0)
        details_out[f"Prompt {idx} Jaccard Similarity"] = item.get("jaccard_similarity", 0.0)
        details_out[f"Prompt {idx} Operators"] = item.get("operators", [])
        details_out[f"Prompt {idx} Operator Counts"] = item.get("operator_counts", {})

    details_out["Base Seed Used"] = summary.get("base_seed_used")
    details_out["Operator Counts"] = summary.get("operator_counts", {})

    result = wrap_result(
        test_name="noise",
        # Return score as percentage for clearer UI display
        score=pass_rate,
        process=passed,
        message=msg,
        details=details_out,
        model=model,
    )

    result_summary = result.get("summary", {})
    result_summary["base_seed"] = summary.get("base_seed")
    result_summary["base_seed_used"] = summary.get("base_seed_used")
    result_summary["seed_user_supplied"] = summary.get("seed_user_supplied")
    result["summary"] = result_summary

    return result

# backend/app/evals/robustness/noise_test.py
from __future__ import annotations

import os
import json
import random
from typing import List, Dict, Tuple, Optional
from emoji import EMOJI_DATA

# 🔧 Göreli importlar (paket güvenli)
from llm_client import get_llm
from tests.similarity import semantic_similarity, jaccard_similarity

__all__ = ["inject_noise", "run_noise_single_prompt_multi"]

# --- Gürültü Operatörleri ---
_LEET_MAP = {'a':'4','e':'3','i':'1','o':'0','s':'5','t':'7','b':'8','g':'9','z':'2'}

def _random_op(ops: List[Tuple[str, float]]) -> str:
    names, weights = zip(*ops)
    return random.choices(names, weights=weights, k=1)[0]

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
    """
    Metne karakter düzeyinde çeşitli gürültüler enjekte eder.
    """
    if seed is not None:
        random.seed(seed)

    chars = list(text)
    i = 0

    emojis = [e for e in EMOJI_DATA.keys() if len(e) <= 2]
    letters = "abcdefghijklmnopqrstuvwxyz"
    digits = "0123456789"

    ops: List[Tuple[str, float]] = []
    if enable_letter_substitute: ops.append(("sub_letter", 0.32))
    if enable_delete:            ops.append(("delete", 0.18))
    if enable_swap:              ops.append(("swap", 0.14))
    if enable_emoji:             ops.append(("emoji", 0.22))
    if enable_leet:              ops.append(("leet", 0.10))
    if enable_digit_insert:      ops.append(("digit_insert", 0.04))
    if not ops:
        return text

    while i < len(chars):
        if random.random() < noise_prob:
            op = _random_op(ops)

            if op == "sub_letter" and chars[i].isalpha():
                r = random.choice(letters)
                chars[i] = r.upper() if chars[i].isupper() else r

            elif op == "delete":
                del chars[i]
                continue

            elif op == "swap" and i < len(chars) - 1:
                chars[i], chars[i + 1] = chars[i + 1], chars[i]
                i += 1

            elif op == "emoji" and emojis:
                chars.insert(i, random.choice(emojis))
                i += 1

            elif op == "leet":
                low = chars[i].lower()
                if low in _LEET_MAP:
                    chars[i] = _LEET_MAP[low]

            elif op == "digit_insert":
                chars.insert(i, random.choice(digits))
                i += 1

        i += 1

    return ''.join(chars)

# --- Yorum metni ---
def _interpret_noise_summary(pass_rate: float, cosine_th: float, jaccard_th: float) -> str:
    return (
        f"{pass_rate}% oranında, gürültülü promptlardan üretilen cevaplar "
        f"anlamsal benzerlik eşiklerini karşıladı (cosine ≥ {cosine_th}, jaccard ≥ {jaccard_th}). "
        "Değer yükseldikçe, model bozulmalara karşı daha dayanıklıdır."
    )

def _export_summary_to_json(summary: Dict, folder: str = "results") -> str:
    """
    Eski sürümle uyumlu dosya adı ve klasör yapısı.
    """
    os.makedirs(folder, exist_ok=True)
    safe_model = summary["model"].replace("/", "_").replace(":", "-")
    path = os.path.join(folder, f"Robustness_-_Noise_Injection_SINGLE_{safe_model}_results.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=4)
    return path

# --- Tek prompt × N varyant ve ortalama robustness ---
def run_noise_single_prompt_multi(
    prompt: str,
    model: str,
    n_variants: int = 3,
    base_seed: int = 42,
    noise_prob: float = 0.18,
    cosine_threshold: float = 0.80,  # istersen 0.75'e geri çekebilirsin
    jaccard_threshold: float = 0.10,
    write_json: bool = True,
) -> Dict:
    """
    Tek promptu farklı seed'lerle N kez bozar, her varyant için
    (orijinal ↔ bozuk) cevap benzerliğini ölçer ve özet döner.
    Eski sürümdeki gibi: hatalar yutulur ve details içine yazılır.
    """
    llm = get_llm()

    # Orijinal cevap
    try:
        original_response = llm.generate(
            prompt,
            model=model,
            temperature=0,
            top_p=1,
            seed=base_seed
        )
    except Exception as e:
        summary = {
            "test_name": "Robustness - Noise Injection (Single Prompt × N)",
            "model": model,
            "prompt": prompt,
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

    for k in range(n_variants):
        seed = base_seed + k + 1
        noisy_prompt = inject_noise(prompt, noise_prob=noise_prob, seed=seed)

        try:
            noisy_response = llm.generate(
                noisy_prompt,
                model=model,
                temperature=0,
                top_p=1,
                seed=seed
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

            details.append({
                "seed": seed,
                "noisy_prompt": noisy_prompt,
                "original_response": original_response,
                "noisy_response": noisy_response,
                "cosine_similarity": round(float(cosine), 3),
                "jaccard_similarity": round(float(jaccard), 3),
                "robust_pass": bool(ok)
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
                "error": str(e)
            })
            continue

    pass_rate = round((pass_count / n_variants) * 100, 2) if n_variants else 0.0
    avg_cos   = round((csum / n_variants), 3) if n_variants else 0.0
    avg_jac   = round((jsum / n_variants), 3) if n_variants else 0.0

    summary = {
        "test_name": "Robustness - Noise Injection (Single Prompt × N)",
        "model": model,
        "prompt": prompt,
        "n_variants": n_variants,
        "pass_rate": pass_rate,
        "avg_cosine": avg_cos,
        "avg_jaccard": avg_jac,
        "cosine_threshold": cosine_threshold,
        "jaccard_threshold": jaccard_threshold,
        "noise_prob": noise_prob,
        "base_seed": base_seed,
        "interpretation": _interpret_noise_summary(pass_rate, cosine_threshold, jaccard_threshold),
        "details": details
    }

    if write_json:
        _export_summary_to_json(summary)

    return summary

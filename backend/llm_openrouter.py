# llm_openrouter.py
import os
import requests
from typing import List, Dict, Any

OPENROUTER_API_KEY_ENV = "OPENROUTER_API_KEY"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Kullanıcıya sunacağın modellerin beyaz listesi (senin verdiğin liste)
ALLOWED_MODELS: List[str] = [
    "google/gemini-2.5-flash-image-preview:free",
    "cognitivecomputations/dolphin-mistral-24b-venice-edition:free",
    "google/gemma-3n-e2b-it:free",
    "mistralai/mistral-small-3.2-24b-instruct:free",
    "deepseek/deepseek-r1-0528-qwen3-8b:free",
    "mistralai/devstral-small-2505:free",
    "qwen/qwen3-4b:free",
    "meta-llama/llama-3.3-8b-instruct:free",
    "qwen/qwen3-30b-a3b:free",
    "qwen/qwen3-14b:free",
    "mistralai/mistral-small-3.1-24b-instruct:free",
    "google/gemma-3-27b-it:free",
    "qwen/qwen2.5-vl-72b-instruct:free",
    "mistralai/mistral-7b-instruct:free",
]

class OpenRouterError(RuntimeError):
    pass

def generate_with_openrouter(model: str, prompt: str, temperature: float = 0.2, max_tokens: int = 512) -> str:
    """
    Tek bir model için OpenRouter'dan chat.completions isteği yapar ve cevabı döndürür.
    """
    api_key = os.getenv(OPENROUTER_API_KEY_ENV)
    if not api_key:
        raise OpenRouterError(f"{OPENROUTER_API_KEY_ENV} environment variable is not set")

    if model not in ALLOWED_MODELS:
        raise OpenRouterError(f"Model not allowed: {model}")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        # İsteğe bağlı: yönlendirme/istatistik için
        "HTTP-Referer": "http://localhost",
        "X-Title": "Readability Service",
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    r = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=60)
    if r.status_code != 200:
        raise OpenRouterError(f"OpenRouter HTTP {r.status_code}: {r.text}")

    data = r.json()
    try:
        text = data["choices"][0]["message"]["content"]
    except Exception:
        raise OpenRouterError(f"Unexpected OpenRouter response format: {data}")

    return (text or "").strip()


def generate_multi(models: List[str], prompt: str, temperature: float = 0.2, max_tokens: int = 512) -> List[Dict[str, Any]]:
    """
    Birden çok model için sırayla üretim yapar. Dönen her eleman:
    {
       "model": "<slug>",
       "answer": "<text>"
    }
    """
    results: List[Dict[str, Any]] = []
    for m in models:
        answer = generate_with_openrouter(m, prompt, temperature=temperature, max_tokens=max_tokens)
        results.append({"model": m, "answer": answer})
    return results


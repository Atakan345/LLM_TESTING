# backend/tests/openrouter.py
import requests

class OpenRouterError(RuntimeError):
    """OpenRouter çağrılarında oluşabilecek hatalar için."""
    pass

def generate_with_openrouter(
    model: str,
    prompt: str,
    api_key: str,
    url: str,
    temperature: float = 0.2,
    max_tokens: int = 512
) -> str:
    """
    Tek bir model için OpenRouter Chat Completions çağır ve metni döndür.

    Argümanlar:
    - model: Frontend veya testten gelen model adı
    - prompt: Kullanıcı veya testten gelen mesaj içeriği
    - api_key: Frontend veya testten gelen API key
    - temperature: Örnekleme sıcaklığı (default 0.2)
    - max_tokens: Üretilecek maksimum token (default 512)

    Dönüş:
    - LLM cevabı string olarak döner. Başındaki/sonundaki boşluklar kırpılır.

    Hatalar:
    - API key yoksa, HTTP hatası alındığında veya JSON parse edilemediğinde OpenRouterError fırlatır.
    """
    if not api_key:
        raise OpenRouterError("API key is required")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost",
        "X-Title": "Readability Service",
    }

    payload = {
        "model": model,
        "url": url,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=60)
    except Exception as e:
        raise OpenRouterError(f"Request failed: {e}")

    if r.status_code != 200:
        raise OpenRouterError(f"OpenRouter HTTP {r.status_code}: {r.text}")

    try:
        data = r.json()
        text = data["choices"][0]["message"]["content"]
    except Exception:
        raise OpenRouterError(f"Unexpected OpenRouter response format: {data if 'data' in locals() else 'No data'}")

    return (text or "").strip()
def chat_with_openrouter(
    *,
    model: str,
    messages: list,
    api_key: str,
    url: str,
    temperature: float = 0.2,
    max_tokens: int = 512,
) -> str:
    """
    Multi-turn chat call to OpenRouter Chat Completions.

    messages example:
    [
      {"role": "user", "content": "<first prompt>"},
      {"role": "assistant", "content": "<model reply>"},
      {"role": "user", "content": "<follow-up prompt>"}
    ]
    """
    if not api_key:
        raise OpenRouterError("API key is required")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost",
        "X-Title": "Readability Service",
    }

    payload = {
        "model": model,
        "url": url,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        r = requests.post(url, headers=headers, json=payload, timeout=60)
    except Exception as e:
        raise OpenRouterError(f"Request failed: {e}")

    if r.status_code != 200:
        raise OpenRouterError(f"OpenRouter HTTP {r.status_code}: {r.text}")

    try:
        data = r.json()
        text = data["choices"][0]["message"]["content"]
    except Exception:
        raise OpenRouterError(f"Unexpected OpenRouter response format: {data if 'data' in locals() else 'No data'}")

    return (text or "").strip()
# backend/tests/openrouter.py
from typing import Optional, Sequence, Mapping

import requests

class OpenRouterError(RuntimeError):
    """OpenRouter çağrılarında oluşabilecek hatalar için."""
    pass

_DEFAULT_TEMPERATURE: Optional[float] = None
_DEFAULT_MAX_TOKENS: Optional[int] = None

def configure_generation(*, temperature: float, max_tokens: int) -> None:
    """İstek bazlı varsayılan sıcaklık ve token limitini ayarlar."""
    global _DEFAULT_TEMPERATURE, _DEFAULT_MAX_TOKENS
    _DEFAULT_TEMPERATURE = float(temperature)
    _DEFAULT_MAX_TOKENS = int(max_tokens)

def _resolve_generation_params(temperature: Optional[float], max_tokens: Optional[int]) -> tuple[float, int]:
    temp = _DEFAULT_TEMPERATURE if temperature is None else temperature
    tokens = _DEFAULT_MAX_TOKENS if max_tokens is None else max_tokens

    if temp is None:
        raise OpenRouterError("temperature is required but was not provided")
    if tokens is None:
        raise OpenRouterError("max_tokens is required but was not provided")

    return float(temp), int(tokens)

def generate_with_openrouter(
    model: str,
    prompt: str,
    api_key: str,
    url: str,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> str:
    """
    Tek bir model için OpenRouter Chat Completions çağır ve metni döndür.

    Argümanlar:
    - model: Frontend veya testten gelen model adı
    - prompt: Kullanıcı veya testten gelen mesaj içeriği
    - api_key: Frontend veya testten gelen API key
    - temperature / max_tokens: İstekten gelen değerler; sağlanmazsa configure_generation ile set edilmelidir

    Dönüş:
    - LLM cevabı string olarak döner. Başındaki/sonundaki boşluklar kırpılır.

    Hatalar:
    - API key yoksa, HTTP hatası alındığında veya JSON parse edilemediğinde OpenRouterError fırlatır.
    """
    if not api_key:
        raise OpenRouterError("API key is required")

    resolved_temperature, resolved_max_tokens = _resolve_generation_params(temperature, max_tokens)
    print(f"DEBUG: generate_with_openrouter - Using max_tokens={resolved_max_tokens}, temperature={resolved_temperature}", flush=True)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    # Only add OpenRouter-specific headers if we are actually calling OpenRouter
    if "openrouter.ai" in url:
        headers["HTTP-Referer"] = "http://localhost"
        headers["X-Title"] = "Readability Service"

    payload = {
        "model": model,
        "url": url,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": resolved_temperature,
        "max_tokens": resolved_max_tokens,
    }

    # Add Ollama-specific options for local calls to ensure max_tokens is respected
    if "localhost" in url or "127.0.0.1" in url:
        payload["options"] = {"num_predict": resolved_max_tokens}

    try:
        # Use longer timeout for local Ollama
        timeout = 300 if "localhost" in url or "127.0.0.1" in url else 120
        r = requests.post(url, headers=headers, json=payload, timeout=timeout)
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
    messages: Sequence[Mapping[str, str]],
    api_key: str,
    url: str,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> str:
    """OpenRouter Chat Completions çağrısını çoklu mesaj desteği ile yapar."""
    print(f"DEBUG: chat_with_openrouter called with model={model}, url={url}", flush=True)
    if not api_key:
        raise OpenRouterError("API key is required")

    history = list(messages or [])
    if not history:
        raise OpenRouterError("messages is required and must contain at least one item")

    resolved_temperature, resolved_max_tokens = _resolve_generation_params(temperature, max_tokens)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    # Only add OpenRouter-specific headers if we are actually calling OpenRouter
    if "openrouter.ai" in url:
        headers["HTTP-Referer"] = "http://localhost"
        headers["X-Title"] = "Readability Service"

    payload = {
        "model": model,
        "url": url,
        "messages": history,
        "temperature": resolved_temperature,
        "max_tokens": resolved_max_tokens,
    }

    # Add Ollama-specific options for local calls
    if "localhost" in url or "127.0.0.1" in url:
        payload["options"] = {"num_predict": resolved_max_tokens}

    retries = 3
    for attempt in range(retries):
        try:
            print(f"DEBUG: Sending request to {url} with model {model} (Attempt {attempt + 1}/{retries})...")
            # Use longer timeout for local Ollama
            timeout = 300 if "localhost" in url or "127.0.0.1" in url else 120
            r = requests.post(url, headers=headers, json=payload, timeout=timeout)
            print(f"DEBUG: Response status: {r.status_code}")
            
            if r.status_code == 502:
                print(f"DEBUG: Received 502 error, retrying...")
                import time
                time.sleep(1)
                continue
                
            if r.status_code != 200:
                print(f"DEBUG: Error response: {r.text}")
                raise OpenRouterError(f"OpenRouter HTTP {r.status_code}: {r.text}")

            data = r.json()
            print(f"DEBUG: Full OpenRouter response: {data}", flush=True)
            message = data["choices"][0]["message"]
            text = message.get("content", "")
            reasoning = message.get("reasoning", "")
            
            # Fallback to reasoning if content is empty
            if not text and reasoning:
                print("DEBUG: Content is empty but reasoning is present, using reasoning as text.")
                text = reasoning

            print(f"DEBUG: Received response content length: {len(text) if text else 0}", flush=True)
            return (text or "").strip()
            
        except Exception as e:
            print(f"DEBUG: Request failed: {e}")
            if attempt == retries - 1:
                raise OpenRouterError(f"Request failed after {retries} attempts: {e}")
            import time
            time.sleep(1)

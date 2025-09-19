# backend/utils/payload_utils.py

def validate_payload(data: dict) -> str | None:
    # Payload içinde gerekli alanlar var mı kontrol eder
    if not isinstance(data, dict):
        return "payload must be a JSON object"

    required_fields = ["model", "api_key", "tests", "prompts", "url", "temperature", "max_tokens"]
    for field in required_fields:
        if field not in data:
            return f"{field} is required"

    # Basit tip kontrolleri
    if not isinstance(data.get("tests"), list):
        return "tests must be a list"
    if not isinstance(data.get("prompts"), dict):
        return "prompts must be an object"

    sentence_counts = data.get("sentence_counts")
    if sentence_counts is not None and not isinstance(sentence_counts, dict):
        return "sentence_counts must be an object"

    try:
        float(data["temperature"])
    except (TypeError, ValueError):
        return "temperature must be a number"

    try:
        int(data["max_tokens"])
    except (TypeError, ValueError):
        return "max_tokens must be an integer"

    return None


def extract_payload_fields(data: dict):
    # Payload'dan gerekli alanları tek satırda çıkarır
    model = data["model"]
    api_key = data["api_key"]
    tests = data["tests"]
    prompts = data["prompts"]
    url = data["url"]
    sentence_counts = data.get("sentence_counts") or {}
    temperature = float(data["temperature"])
    max_tokens = int(data["max_tokens"])
    return model, api_key, tests, prompts, url, sentence_counts, temperature, max_tokens

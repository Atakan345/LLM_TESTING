# flask_api.py (EN-only, no duplication & no only_answers)
import os
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from flask import Flask, request, jsonify
from werkzeug.exceptions import BadRequest
from dotenv import load_dotenv

load_dotenv()  # .env'den OPENROUTER_API_KEY okuyacağız

# --- Internal ---
from backend.tests.readability import readability_analyze, ReadabilityReport
from llm_openrouter import generate_multi, ALLOWED_MODELS

app = Flask(__name__)

# ----------------------------
# Helpers: save JSON
# ----------------------------
def save_json_to_file(data: Dict[str, Any], folder: str = "results") -> str:
    """Store run results as a timestamped JSON file under results/."""
    os.makedirs(folder, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"readability_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path

# ----------------------------
# Report transformers
# ----------------------------
def report_summary(r: ReadabilityReport, test_name: str, details: Dict[str, Any]) -> Dict[str, Any]:
    """
    Summary çıktısını istenilen formatta döndürür:
    {
      "test": test_name,
      "score": r.score,
      "process": r.process,
      "message": r.message,
      "details": { ... geniş detay ... }
    }
    """
    return {
        "test": test_name,
        "score": r.score,
        "process": r.process,
        "message": r.message,
        "details": details
    }

def report_details(r: ReadabilityReport) -> Dict[str, Any]:
    """Detaylı metrikler (örnek yapıyla birebir)."""
    return {
        "ok": r.process,
        "message": r.message,
        "lang": r.lang,
        "score_name": r.score_name,
        "score": r.score,
        "level": r.level,
        "sentences": r.sentences,
        "words": r.words,
        "syllables": r.syllables,
        "avg_words_per_sentence": r.avg_words_per_sentence,
        "avg_syllables_per_word": r.avg_syllables_per_word,
        "raw": r.raw,
    }

# ----------------------------
# Endpoint: /generate-and-analyze (EN only)
# ----------------------------
@app.route("/generate-and-analyze", methods=["POST"])
def generate_and_analyze():
    """
    Request JSON:
    {
      "prompt": "...",
      "models": ["meta-llama/llama-3.3-8b-instruct:free"],
      "temperature": 0.2,
      "max_tokens": 512,
      "min_words": 20,
      "min_sentences": 1,
      "save_to_file": true
    }
    """
    try:
        payload = request.get_json(force=True, silent=False)
    except BadRequest:
        return jsonify({"error": "Invalid JSON"}), 400

    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    prompt: str = payload.get("prompt", "")
    models: List[str] = payload.get("models", [])
    temperature: float = float(payload.get("temperature", 0.2))
    max_tokens: int = int(payload.get("max_tokens", 512))
    min_words: int = int(payload.get("min_words", 20))
    min_sentences: int = int(payload.get("min_sentences", 1))
    save_to_file: bool = bool(payload.get("save_to_file", True))

    # required fields
    if not prompt:
        return jsonify({"error": "Field 'prompt' is required."}), 400
    if not models or not isinstance(models, list):
        return jsonify({"error": "Field 'models' must be a non-empty list."}), 400

    # model allowlist
    invalid = [m for m in models if m not in ALLOWED_MODELS]
    if invalid:
        return jsonify({
            "error": "Invalid models present.",
            "invalid": invalid,
            "allowed_models": ALLOWED_MODELS
        }), 400

    # 1) Generate text(s)
    try:
        generations = generate_multi(
            models, prompt, temperature=temperature, max_tokens=max_tokens
        )
        # -> [{"model": "<slug>", "answer": "<text>"} ...]
    except Exception as e:
        return jsonify({"error": f"OpenRouter generate error: {str(e)}"}), 400

    # 2) English readability analysis only
    results: List[Dict[str, Any]] = []
    for item in generations:
        model = item["model"]
        answer = item["answer"]

        r_en = readability_analyze(
            answer, lang="en", min_words=min_words, min_sentences=min_sentences
        )

        # details: analiz metrikleri + model ve answer eklendi
        details_obj = report_details(r_en)
        details_obj = {
            **details_obj,
            "model": model,
            "answer": answer
        }

        summary_obj = report_summary(
            r=r_en,
            test_name="Readability (Flesch)",
            details=details_obj
        )

        # Son yapıda duplication yok: yalnızca summary tutuluyor
        results.append({
            "analyses": [
                {"summary": summary_obj}
            ]
        })

    # 3) Response payload (only_answers kaldırıldı)
    response_payload = {
        "prompt": prompt,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "min_words": min_words,
        "min_sentences": min_sentences,
        "results": results
    }

    # 4) Save (optional)
    saved_path: Optional[str] = None
    if save_to_file:
        saved_path = save_json_to_file(response_payload)

    # 5) Return
    return jsonify({**response_payload, "saved_path": saved_path}), 200


if __name__ == "__main__":
    # export FLASK_ENV=development
    # export OPENROUTER_API_KEY=...
    app.run(host="0.0.0.0", port=8000, debug=True)

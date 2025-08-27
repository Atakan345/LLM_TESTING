# flask_api.py
import os
import json
from datetime import datetime
from typing import Optional, List, Dict, Any, Literal
from flask import Flask, request, jsonify
from werkzeug.exceptions import BadRequest

from dotenv import load_dotenv
load_dotenv()  # .env dosyasını yükle


from readability import readability_analyze, ReadabilityReport  # senin dosyan
from llm_openrouter import generate_multi, ALLOWED_MODELS

Mode = Literal["tr", "en", "both"]

app = Flask(__name__)

# ----------------------------
# JSON dosyaya kaydetme yardımcıları
# ----------------------------
def save_json_to_file(data: Dict[str, Any], folder: str = "results") -> str:
    os.makedirs(folder, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"readability_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path

# ----------------------------
# Rapor dönüştürücüler
# ----------------------------
def report_summary(r: ReadabilityReport) -> Dict[str, Any]:
    return {
        "ok": r.ok,
        "message": r.message,
        "algorithm": r.score_name,   # "Ateşman" | "Flesch"
        "lang": r.lang,              # "tr" | "en"
        "score": r.score,
        "level": r.level
    }

def report_details(r: ReadabilityReport) -> Dict[str, Any]:
    return {
        "ok": r.ok,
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
# Endpoint: /generate-and-analyze
# ----------------------------
@app.route("/generate-and-analyze", methods=["POST"])
def generate_and_analyze():
    """
    İstek gövdesi (JSON):
    {
      "prompt": "....",
      "models": ["meta-llama/llama-3.3-8b-instruct:free", "qwen/qwen3-14b:free"],  # 1 veya birden çok
      "mode": "tr" | "en" | "both",    # okunabilirlik analizi
      "temperature": 0.2,
      "max_tokens": 512,
      "min_words": 20,
      "min_sentences": 1,
      "save_to_file": true             # opsiyonel; true ise results/ klasörüne kaydeder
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
    mode: str = payload.get("mode", "tr")
    temperature: float = float(payload.get("temperature", 0.2))
    max_tokens: int = int(payload.get("max_tokens", 512))
    min_words: int = int(payload.get("min_words", 20))
    min_sentences: int = int(payload.get("min_sentences", 1))
    save_to_file: bool = bool(payload.get("save_to_file", True))

    if not prompt:
        return jsonify({"error": "Field 'prompt' is required."}), 400
    if not models or not isinstance(models, list):
        return jsonify({"error": "Field 'models' must be a non-empty list."}), 400

    # Model doğrulama
    invalid = [m for m in models if m not in ALLOWED_MODELS]
    if invalid:
        return jsonify({
            "error": "Invalid models present.",
            "invalid": invalid,
            "allowed_models": ALLOWED_MODELS
        }), 400

    # 1) Her model için OpenRouter'dan cevap üret
    try:
        generations = generate_multi(models, prompt, temperature=temperature, max_tokens=max_tokens)
        # generations: [{ "model": "<slug>", "answer": "<text>" }, ...]
    except Exception as e:
        return jsonify({"error": f"OpenRouter generate error: {str(e)}"}), 400

    # 2) Cevapları okunabilirlik analizine sok
    results: List[Dict[str, Any]] = []
    for item in generations:
        model = item["model"]
        answer = item["answer"]

        analyses_for_model: List[Dict[str, Any]] = []

        if mode in ("tr", "both"):
            r_tr = readability_analyze(answer, lang="tr", min_words=min_words, min_sentences=min_sentences)
            analyses_for_model.append({
                "summary": report_summary(r_tr),
                "details": report_details(r_tr)
            })

        if mode in ("en", "both"):
            r_en = readability_analyze(answer, lang="en", min_words=min_words, min_sentences=min_sentences)
            analyses_for_model.append({
                "summary": report_summary(r_en),
                "details": report_details(r_en)
            })

        results.append({
            "model": model,
            "answer": answer,
            "analyses": analyses_for_model
        })

    # 3) Nihai JSON payload
    response_payload = {
        "prompt": prompt,
        "mode": mode,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "min_words": min_words,
        "min_sentences": min_sentences,
        "results": results
    }

    # 4) Dosyaya kaydet (opsiyonel)
    saved_path: Optional[str] = None
    if save_to_file:
        saved_path = save_json_to_file(response_payload)

    # 5) API yanıtı
    return jsonify({
        **response_payload,
        "saved_path": saved_path
    }), 200


if __name__ == "__main__":
    # Geliştirme için:
    # export FLASK_ENV=development
    # export OPENROUTER_API_KEY=...
    app.run(host="0.0.0.0", port=8000, debug=True)


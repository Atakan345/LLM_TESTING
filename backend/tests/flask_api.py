"""
LLM yanıtı üretip okunabilirlik (EN/Flesch) hesaplayan Flask API.

Uç noktalar
- POST /generate-and-analyze: Kullanıcı prompt'u ve model listesi alır,
  OpenRouter ile yanıt üretir ve her biri için İngilizce Flesch okunabilirliğini
  hesaplar.

Kalıcılık
- `results/` altında zaman damgalı bir JSON dosyası kaydeder. Dosyada yalnızca
  "summary" anahtarını içeren nesneler listesi bulunur. Summary içindeki
  "details" alanında okunabilirlik metrikleri yer alır.
"""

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
from backend.tests.readability import (
    readability_analyze,
    ReadabilityReport,
    generate_multi,
    generate_with_llm,
    ALLOWED_MODELS,
)

app = Flask(__name__)

# ----------------------------
# Yardımcılar: JSON kaydetme
# ----------------------------
# Girişler: data (kaydedilecek veri), folder (klasör adı, varsayılan results).
def save_json_to_file(data: Any, folder: str = "results") -> str:
    """JSON serileştirilebilir `data`yı `results/` altında zaman damgalı bir
    adla kaydet.

    Argümanlar
    - data: `json.dump` ile serileştirilebilen herhangi bir nesne.
    - folder: Hedef klasör (varsayılan: results).

    Dönüş
    - Kaydedilen JSON dosyasının tam yolu.
    """
    os.makedirs(folder, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"readability_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path

# ----------------------------
# Rapor dönüştürücüler
# ----------------------------
def report_summary(r: ReadabilityReport, test_name: str, details: Dict[str, Any]) -> Dict[str, Any]:
    """Arayüzün tükettiği kompakt summary nesnesini oluşturur.

    Anahtarlar
    - test: İnsan tarafından okunabilir test adı (örn. "Readability (Flesch)").
    - score: Sayısal Flesch skoru ya da None.
    - process: Analizden gelen başarı bayrağı (bool).
    - message: Durum ya da hata mesajı.
    - details: Arayüz için biçimlenmiş tam metrik nesnesi.
    """
    return {
        "test": test_name,
        "score": r.score,
        "process": r.process,
        "message": r.message,
        "details": details
    }

def report_details(r: ReadabilityReport, *, answer: str, model: str) -> Dict[str, Any]:
    """İlk anahtar olarak 'answer' bulunan metrik/detay nesnesini oluşturur.

    Toplam metrikleri ve sayaçları, kullanılan modeli ve özgün yanıt metnini
    içerir.
    """
    return {
        # İstenen: answer başta
        "answer": answer,
        # Örnek çıktıyla uyumlu bir sıralama tercih edildi
        "avg_syllables_per_word": r.avg_syllables_per_word,
        "avg_words_per_sentence": r.avg_words_per_sentence,
        "lang": r.lang,
        "level": r.level,
        "message": r.message,
        "model": model,
        "ok": r.process,
        "raw": r.raw,
        "score": r.score,
        "score_name": r.score_name,
        "sentences": r.sentences,
        "syllables": r.syllables,
        "words": r.words,
    }

# ----------------------------
# Uç nokta: /generate-and-analyze (yalnızca EN)
# ----------------------------

# Bir veya birden fazla seçili yapay zekaya aynı prompt’u gönderir, dönen cevapları İngilizce okunabilirlik (Flesch) açısından analiz eder, sonuçları toparlar ve istenirse dosyaya kaydeder.
@app.route("/generate-and-analyze", methods=["POST"])
def generate_and_analyze():
    """OpenRouter ile üret ve İngilizce okunabilirliği analiz et.

    İstek JSON
    - prompt (str, zorunlu): Modele gönderilecek kullanıcı girdisi.
    - models (list[str], zorunlu): ALLOWED_MODELS içinde olmalı.
    - temperature (float, opsiyonel): Varsayılan 0.2.
    - max_tokens (int, opsiyonel): Varsayılan 512.
    - min_words (int, opsiyonel): Kısa metin eşiği (varsayılan 20).
    - min_sentences (int, opsiyonel): Kısa metin eşiği (varsayılan 1).
    - save_to_file (bool, opsiyonel): results/ altına kaydet (varsayılan True).
    - api_url (str, opsiyonel): Özel sağlayıcı URL’si (liste dışı model için zorunlu).
    - api_key (str, opsiyonel): Özel sağlayıcı API anahtarı (liste dışı model için zorunlu).

    Yanıt JSON
    - Arayüze uygun olacak şekilde istek parametrelerini ve `results` alanını
      içerir.
    - Diske; yalnızca [{ "summary": { ...details... } }] içeren bir dosya
      kaydedilir.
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
    api_url: Optional[str] = payload.get("api_url")
    api_key: Optional[str] = payload.get("api_key")

    # required fields
    if not prompt:
        return jsonify({"error": "Field 'prompt' is required."}), 400
    if not models or not isinstance(models, list):
        return jsonify({"error": "Field 'models' must be a non-empty list."}), 400

    # model allowlist
    invalid = [m for m in models if m not in ALLOWED_MODELS]
    if invalid:
        # Liste dışı model varsa, api_url ve api_key zorunlu
        if not api_url or not api_key:
            return jsonify({
                "error": "Custom models require 'api_url' and 'api_key' in payload.",
                "invalid": invalid,
                "allowed_models": ALLOWED_MODELS
            }), 400

    # 1) Generate text(s)
    try:
        if len(models) == 1:
            # Tek model seçilmişse, yalnızca o model için üretim yap
            m = models[0]
            answer = generate_with_llm(
                m,
                prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                api_url=api_url,
                api_key=api_key,
            )
            generations = [{"model": m, "answer": answer}]
        else:
            # Birden fazla model için sırayla üretim yap
            generations = generate_multi(
                models,
                prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                api_url=api_url,
                api_key=api_key,
            )
            # -> [{"model": "<slug>", "answer": "<text>"} ...]
    except Exception as e:
        return jsonify({"error": f"OpenRouter generate error: {str(e)}"}), 400

    # 2) English readability analysis only
    results: List[Dict[str, Any]] = []
    file_items: List[Dict[str, Any]] = []  # Kaydedilecek minimal yapı: sadece summary ve details
    for item in generations:
        model = item["model"]
        answer = item["answer"]

        r_en = readability_analyze(
            answer, lang="en", min_words=min_words, min_sentences=min_sentences
        )

        # details: analiz metrikleri + model ve answer eklendi
        details_obj = report_details(r_en, answer=answer, model=model)

        summary_obj = report_summary(
            r=r_en,
            test_name="Readability (Flesch)",
            details=details_obj
        )

        # API yanıtı için: sadece summary tutuyoruz
        results.append({
            "analyses": [
                {"summary": summary_obj}
            ]
        })
        # Dosyaya yazmak için: yalnızca summary; details bu summary içinde yer alır
        file_items.append({
            "summary": summary_obj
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
        # İstenen gereksinim: JSON dosyasında sadece summary ve details bulunsun
        saved_path = save_json_to_file(file_items)

    # 5) Return
    return jsonify({**response_payload, "saved_path": saved_path}), 200


@app.route("/analyze-single", methods=["POST"])
def analyze_single():
    """Tek model için üretim + EN okunabilirlik analizi.

    İstek JSON
    - prompt (str, zorunlu)
    - model (str, zorunlu) — ALLOWED_MODELS içinde olmalı
    - temperature (float, opsiyonel)
    - max_tokens (int, opsiyonel)
    - min_words (int, opsiyonel)
    - min_sentences (int, opsiyonel)
    - save_to_file (bool, opsiyonel)
    - api_url (str, opsiyonel): Özel sağlayıcı URL’si (liste dışı model için zorunlu)
    - api_key (str, opsiyonel): Özel sağlayıcı API anahtarı (liste dışı model için zorunlu)

    Yanıt JSON
    - results: [ { "summary": { ...details... } } ]
    - saved_path: Kaydedilen dosya yolu (save_to_file=True ise)
    - prompt, model, temperature, max_tokens, min_words, min_sentences
    """
    try:
        payload = request.get_json(force=True, silent=False) # UI’den gelen JSON gövde burada Python sözlüğüne (dict) çevrilir.
    except BadRequest:
        return jsonify({"error": "Invalid JSON"}), 400

    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    prompt = payload.get("prompt", "")
    model = payload.get("model")

    # Opsiyonel parametreler
    temperature = float(payload.get("temperature", 0.2))
    max_tokens = int(payload.get("max_tokens", 512))
    min_words = int(payload.get("min_words", 20))
    min_sentences = int(payload.get("min_sentences", 1))
    save_to_file = bool(payload.get("save_to_file", True))
    api_url: Optional[str] = payload.get("api_url")
    api_key: Optional[str] = payload.get("api_key")

    # Doğrulamalar
    if not prompt:
        return jsonify({"error": "Field 'prompt' is required."}), 400
    if not model or not isinstance(model, str):
        return jsonify({"error": "Field 'model' must be a non-empty string."}), 400
    if model not in ALLOWED_MODELS and (not api_url or not api_key):
        return jsonify({
            "error": "Custom model requires 'api_url' and 'api_key' in payload.",
            "invalid": [model],
            "allowed_models": ALLOWED_MODELS
        }), 400

    # Cevap üretimi
    try:
        answer = generate_with_llm(
            model,
            prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            api_url=api_url,
            api_key=api_key,
        )
    except Exception as e:
        return jsonify({"error": f"OpenRouter generate error: {str(e)}"}), 400
    
    # İngilizce readability analizi
    r_en = readability_analyze(answer, lang="en", min_words=min_words, min_sentences=min_sentences)

    details_obj = report_details(r_en, answer=answer, model=model)
    summary_obj = report_summary(r_en, test_name="Readability (Flesch)", details=details_obj)

    file_items = [{"summary": summary_obj}]

    response_payload = {
        "prompt": prompt,
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "min_words": min_words,
        "min_sentences": min_sentences,
        "results": file_items,
    }
    # Zaman damgalı bir JSON dosyasına kaydeder. Dosya yolu yanıta saved_path olarak eklenir.
    saved_path = None
    if save_to_file:
        saved_path = save_json_to_file(file_items)

    # UI, burada dönen JSON’u ekranda gösterir.
    return jsonify({**response_payload, "saved_path": saved_path}), 200


@app.route("/models", methods=["GET"])
def list_models():
    """İzinli modelleri listele (UI için)."""
    return jsonify({"allowed_models": ALLOWED_MODELS}), 200


if __name__ == "__main__":
    # export FLASK_ENV=development
    # export OPENROUTER_API_KEY=...
    app.run(host="0.0.0.0", port=8000, debug=True)

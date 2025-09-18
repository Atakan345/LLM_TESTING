# app.py
import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from utils.payload_utils import validate_payload, extract_payload_fields
from utils.test_runner import run_tests_concurrently

app = Flask(__name__)
# Preserve key insertion order in JSON responses (Flask defaults to sorting)
app.config["JSON_SORT_KEYS"] = False
CORS(app)

# .flaskenv'den ayarları alıyoruz, default değerleri de ekledik
MAX_WORKERS = int(os.getenv("MAX_THREADS", 16))
TESTS_FOLDER = os.getenv("TESTS_FOLDER", "tests")
RESULTS_FOLDER = os.getenv("RESULTS_FOLDER", "results")


@app.route("/run-tests", methods=["POST"])
def run_tests():
    data = request.json

    error = validate_payload(data) #  Payload analiz ve doğrulama
    if error:
        return jsonify({"error": error}), 400  #400 = istemci yanlış veya eksik veri gönderdi, sunucu bunu işleyemedi.

    #  Payload alanlarını tek fonksiyonla al
    model, api_key, tests, prompts, url, sentence_counts = extract_payload_fields(data)

    #  Testleri çalıştır
    results = run_tests_concurrently(tests, prompts, sentence_counts, model, api_key, url, MAX_WORKERS, TESTS_FOLDER)

    return jsonify({"results": results})    # JSON döndür

if __name__ == "__main__":
    app.run(debug=True, port=5000)

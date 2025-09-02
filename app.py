import os
import json
from datetime import datetime
from typing import Any, Dict, List
from flask import Flask, request, jsonify
from flask_cors import CORS
from concurrent.futures import ThreadPoolExecutor, as_completed

# Buraya gerçek test fonksiyonlarını import et
from backend.tests.readability import readability_analyze, ReadabilityReport
from question_cetegorization import HybridQuestionCategorizer
from llm_openrouter import generate_with_openrouter

# ----------------------------
# Flask ve CORS ayarları
# ----------------------------
app = Flask(__name__)
CORS(app)  # Vue frontend farklı porttan gelirse CORS sorununu çözer

# ----------------------------
# Konfigürasyon
# ----------------------------
MAX_THREADS = int(os.getenv("MAX_THREADS", 16))
RESULTS_FOLDER = os.getenv("RESULTS_FOLDER", "results")

# ----------------------------
# JSON dosyaya kaydetme
# ----------------------------
def save_json_to_file(data: Dict[str, Any], folder: str = RESULTS_FOLDER) -> str:
    os.makedirs(folder, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"results_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path

# ----------------------------
# Tek test çalıştırma
# ----------------------------
def run_single_test(test_name: str, prompt: str, api_key: str, model: str) -> Dict[str, Any]:
    try:
        if test_name == "readability":
            report: ReadabilityReport = readability_analyze(prompt, lang="tr")  # örnek: Türkçe
            return {
                "test": "readability",
                "summary": {
                    "ok": report.ok,
                    "score": report.score,
                    "level": report.level
                },
                "details": report.__dict__
            }
        elif test_name == "categorization":
            # Hybrid kategorileme: kural -> ML -> LLM (OpenRouter fallback)
            class OpenRouterClient:
                def query_model(self, prompt_text: str, model_name: str, temperature: float = 0.2) -> str:
                    return generate_with_openrouter(model_name, prompt_text, temperature=temperature, max_tokens=64)

            categorizer = HybridQuestionCategorizer()
            client = OpenRouterClient()
            category, method = categorizer.hybrid_categorize(
                prompt, client, model_name=model, temperature=0.2
            )

            return {
                "test": "categorization",
                "prompt": prompt,
                "model": model,
                "category": category,
                "method": method
            }
        # Buraya diğer test fonksiyonlarını ekleyebilirsin
        return {"test": test_name, "error": "Test fonksiyonu bulunamadı"}
    except Exception as e:
        return {"test": test_name, "error": str(e)}

# ----------------------------
# Endpoint: /run-tests
# ----------------------------
@app.route("/run-tests", methods=["POST"])
def run_tests():
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    prompt = data.get("prompt", "")
    model = data.get("model", "")
    api_key = data.get("api_key")
    selected_tests: List[str] = data.get("tests", [])

    # Zorunlu alan kontrolü
    if not prompt:
        return jsonify({"error": "Field 'prompt' is required"}), 400
    if not selected_tests:
        return jsonify({"error": "At least one test must be selected"}), 400
    if not api_key:
        return jsonify({"error": "API key is required"}), 400

    results: Dict[str, Any] = {}

    # ThreadPoolExecutor ile paralel test çalıştırma
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        future_to_test = {
            executor.submit(run_single_test, test, prompt, api_key, model): test
            for test in selected_tests
        }

        for future in as_completed(future_to_test):
            test_name = future_to_test[future]
            try:
                results[test_name] = future.result()
            except Exception as e:
                results[test_name] = {"error": str(e)}

    # JSON olarak kaydet (opsiyonel)
    saved_path = save_json_to_file({"prompt": prompt, "model": model, "results": results})

    return jsonify({
        "prompt": prompt,
        "model": model,
        "results": results,
        "saved_path": saved_path
    }), 200

# ----------------------------
# Flask app çalıştırma
# ----------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

















"""import os
import json
from datetime import datetime
from typing import Any, Dict, List
from flask import Flask, request, jsonify
from flask_cors import CORS
from concurrent.futures import ThreadPoolExecutor, as_completed

from readability import readability_analyze, ReadabilityReport

app = Flask(__name__)
CORS(app)

MAX_THREADS = 16
RESULTS_FOLDER = "results"

# ----------------------------
# JSON dosyaya kaydetme
# ----------------------------
def save_json_to_file(data: Dict[str, Any], folder: str = RESULTS_FOLDER) -> str:
    os.makedirs(folder, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"results_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path

# ----------------------------
# Tek test çalıştırma
# ----------------------------
def run_single_test(test_name: str, prompt: str, api_key: str, model: str) -> Dict[str, Any]:
    if test_name == "readability":
        report = readability_analyze(prompt, lang="tr")  # örnek: Türkçe
        return {
            "test": "readability",
            "summary": {
                "ok": report.ok,
                "score": report.score,
                "level": report.level
            },
            "details": report.__dict__
        }
    # Diğer testler buraya eklenebilir
    return {"test": test_name, "error": "Test fonksiyonu bulunamadı"}

# ----------------------------
# Endpoint: /run-tests
# ----------------------------
@app.route("/run-tests", methods=["POST"])
def run_tests():
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    prompt = data.get("prompt", "")
    model = data.get("model", "")
    api_key = data.get("api_key")
    selected_tests: List[str] = data.get("tests", [])

    if not prompt:
        return jsonify({"error": "Field 'prompt' is required"}), 400
    if not selected_tests:
        return jsonify({"error": "At least one test must be selected"}), 400
    if not api_key:
        return jsonify({"error": "API key is required"}), 400

    results: Dict[str, Any] = {}

    # ThreadPoolExecutor ile paralel test çalıştırma
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        future_to_test = {
            executor.submit(run_single_test, test, prompt, api_key, model): test
            for test in selected_tests
        }

        for future in as_completed(future_to_test):
            test_name = future_to_test[future]
            try:
                results[test_name] = future.result()
            except Exception as e:
                results[test_name] = {"error": str(e)}

    # JSON olarak kaydet (opsiyonel)
    saved_path = save_json_to_file({"prompt": prompt, "results": results})

    return jsonify({
        "prompt": prompt,
        "model": model,
        "results": results,
        "saved_path": saved_path
    }), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)"""

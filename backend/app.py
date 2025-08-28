import os
import json
from datetime import datetime
from typing import Any, Dict, List
from flask import Flask, request, jsonify
from flask_cors import CORS
from concurrent.futures import ThreadPoolExecutor, as_completed
import importlib


from tests.readability import readability_analyze
# ----------------------------
# Flask ve CORS ayarları
# ----------------------------
app = Flask(__name__)
CORS(app)

# ----------------------------
# Configuration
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
# Tek test çalıştırma (dynamic import)
# ----------------------------
def run_single_test(test_name: str, prompt: str, api_key: str, model: str) -> Dict[str, Any]:
    try:
        # tests klasöründen dinamik import
        test_module = importlib.import_module(f"tests.{test_name}")
        if hasattr(test_module, "run_test"):
            report = test_module.run_test(prompt, api_key=api_key, model=model)
            return {"test": test_name, "result": report}
        else:
            return {"test": test_name, "error": "run_test fonksiyonu bulunamadı"}
    except ModuleNotFoundError:
        return {"test": test_name, "error": "Test modülü bulunamadı"}
    except Exception as e:
        return {"test": test_name, "error": str(e)}

# ----------------------------
# Endpoints: 
# ----------------------------

@app.route("/add-model", methods=["POST"])
def add_model():
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    name = data.get("name")
    api_key = data.get("api_key")
    description = data.get("description", "")

    if not name or not api_key:
        return jsonify({"error": "Name and API key are required"}), 400

    # Şu an için basitçe console'a yazdırıyoruz, ileride DB veya dosyaya kaydedebilirsin
    print(f"Yeni model eklendi: Name={name}, API Key={api_key}, Description={description}")

    return jsonify({
        "status": "success",
        "model": {"name": name, "api_key": api_key, "description": description}
    })

@app.route("/run-tests", methods=["POST"])
def run_tests():
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    model = data.get("model", "")
    api_key = data.get("api_key")
    selected_tests: List[str] = data.get("tests", [])
    prompts: Dict[str, str] = data.get("prompts", {})  # ------------------ Burada prompt'ları alıyoruz

    if not selected_tests:
        return jsonify({"error": "At least one test must be selected"}), 400
    if not api_key:
        return jsonify({"error": "API key is required"}), 400

    results: Dict[str, Any] = {}

    def run_single_test(test_name: str) -> Dict[str, Any]:
        try:
            if test_name == "readability":
                prompt = prompts.get("readability", "")  # ------------------- Readability prompt'u al
                report = readability_analyze(prompt, lang="tr")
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
        except Exception as e:
            return {"test": test_name, "error": str(e)}

    # ThreadPoolExecutor ile paralel çalıştır
    from concurrent.futures import ThreadPoolExecutor, as_completed
    MAX_THREADS = 16
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        future_to_test = {executor.submit(run_single_test, test): test for test in selected_tests}
        for future in as_completed(future_to_test):
            test_name = future_to_test[future]
            try:
                results[test_name] = future.result()
            except Exception as e:
                results[test_name] = {"error": str(e)}

    print("Test sonuçları:", results)

    return jsonify({
        "model": model,
        "results": results
    }), 200


"""@app.route("/run-tests", methods=["POST"])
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
    saved_path = save_json_to_file({"prompt": prompt, "model": model, "results": results})

    return jsonify({
        "prompt": prompt,
        "model": model,
        "results": results,
        "saved_path": saved_path
    }), 200"""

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

# Buraya gerçek test fonksiyonlarını import et
from tests.readability import readability_analyze, ReadabilityReport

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
    app.run(host="0.0.0.0", port=5000, debug=True)"""

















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

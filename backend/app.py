from flask import Flask, request, jsonify
from flask_cors import CORS
import importlib
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

app = Flask(__name__)
CORS(app)

TESTS_FOLDER = "tests"
MAX_WORKERS = 4  # Paralel test sayısı (ThreadPool)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)  # EKLENDİ: backend klasörü import için
sys.path.append(os.path.join(BASE_DIR, "tests"))  # EKLENDİ: tests alt klasörü import için


# Dinamik test modüllerini yükleme
def load_test_module(test_name: str):
    try:
        module_path = f"{TESTS_FOLDER}.{test_name}"
        module = importlib.import_module(module_path)
        if not hasattr(module, "run_test"):
            raise AttributeError(f"{test_name} does not have a run_test function")
        return module
    except Exception as e:
        print(f"Error loading {test_name}: {e}")
        return None

# Test çalıştırma fonksiyonu
def run_single_test(module_name: str, prompt: str, model: str, api_key: str, url:str):
    module = load_test_module(module_name)
    if module is None:
        return {
            "test": module_name,
            "score": 0,
            "process": False,
            "message": f"Module {module_name} not found or invalid",
            "details": {}
        }
    try:
        return module.run_test(prompt, api_key, model, url)
    except Exception as e:
        return {
            "test": module_name,
            "score": 0,
            "process": False,
            "message": f"Exception during test: {e}",
            "details": {}
        }

@app.route("/run-tests", methods=["POST"])
def run_tests():
    data = request.json

    print("📩 Gelen payload:", data)   # <-- Debug için ekledik

    model = data.get("model")
    api_key = data.get("api_key")
    tests = data.get("tests", [])
    prompts = data.get("prompts", {})
    url = data.get("url")

    """# Debug için ayrı ayrı da yazdırabiliriz
    print("➡️ Model:", model)
    print("➡️ API Key:", api_key[:10] + "..." if api_key else None)
    print("➡️ Tests:", tests)
    print("➡️ Prompts:", prompts)
    print("➡️ Url:", url)
    """

    if not model or not api_key or not tests:
        return jsonify({"error": "model, api_key, and tests are required"}), 400

    results = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_test = {
            executor.submit(run_single_test, t, prompts.get(t, ""), model, api_key, url): t
            for t in tests
        }
        for future in as_completed(future_to_test):
            test_name = future_to_test[future]
            try:
                results[test_name] = future.result()
            except Exception as e:
                results[test_name] = {
                    "test": test_name,
                    "score": 0,
                    "process": False,
                    "message": f"Exception: {e}",
                    "details": {}
                }

    print("Test sonuçları:", results)  # <-- Test sonuçlarını yazdır
    return jsonify({"results": results})

if __name__ == "__main__":
    app.run(debug=True, port=5000)

















"""from flask import Flask, request, jsonify
from flask_cors import CORS
import importlib
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

app = Flask(__name__)
CORS(app)

TESTS_FOLDER = "tests"
MAX_WORKERS = 4  # Paralel test sayısı (ThreadPool)

# Dinamik test modüllerini yükleme
def load_test_module(test_name: str):
    try:
        module_path = f"{TESTS_FOLDER}.{test_name}"
        module = importlib.import_module(module_path)
        if not hasattr(module, "run_test"):
            raise AttributeError(f"{test_name} does not have a run_test function")
        return module
    except Exception as e:
        print(f"Error loading {test_name}: {e}")
        return None

# Test çalıştırma fonksiyonu
def run_single_test(module_name: str, prompt: str, model: str, api_key: str):
    module = load_test_module(module_name)
    if module is None:
        return {
            "test": module_name,
            "score": 0,
            "process": False,
            "message": f"Module {module_name} not found or invalid",
            "details": {}
        }
    try:
        return module.run_test(prompt, api_key, model)
    except Exception as e:
        return {
            "test": module_name,
            "score": 0,
            "process": False,
            "message": f"Exception during test: {e}",
            "details": {}
        }

@app.route("/run-tests", methods=["POST"])
def run_tests():
    data = request.json
    model = data.get("model")
    api_key = data.get("api_key")
    tests = data.get("tests", [])
    prompts = data.get("prompts", {})

    if not model or not api_key or not tests:
        return jsonify({"error": "model, api_key, and tests are required"}), 400

    results = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_test = {
            executor.submit(run_single_test, t, prompts.get(t, ""), model, api_key): t
            for t in tests
        }
        for future in as_completed(future_to_test):
            test_name = future_to_test[future]
            try:
                results[test_name] = future.result()
            except Exception as e:
                results[test_name] = {
                    "test": test_name,
                    "score": 0,
                    "process": False,
                    "message": f"Exception: {e}",
                    "details": {}
                }

    return jsonify({"results": results})

if __name__ == "__main__":
    app.run(debug=True, port=5000)"""

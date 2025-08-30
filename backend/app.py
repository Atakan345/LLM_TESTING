# backend/app.py
import os
import json
import importlib
import importlib.util
from datetime import datetime
from typing import Any, Dict, List
from flask import Flask, request, jsonify
from flask_cors import CORS
from concurrent.futures import ThreadPoolExecutor, as_completed

# Tek tip sonuç şeması kullanan test modülleri beklenir:
# her test dosyası: tests/<test_name>.py ve içinde run_test(prompt, api_key, model) döner.
# Dönen şema: { "test","score","process","message","details" }

app = Flask(__name__)
CORS(app)

MAX_THREADS = int(os.getenv("MAX_THREADS", 16))
RESULTS_FOLDER = os.getenv("RESULTS_FOLDER", "results")


# Frontend test IDs mapped to Python modules
TEST_ID_MAP: Dict[str, str] = {
    "noise": "noise_test",
    "readability": "readability",
}

def save_json_to_file(data: Dict[str, Any], folder: str = RESULTS_FOLDER) -> str:
    os.makedirs(folder, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"results_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def _resolve_module(test_name: str):
    """tests.<name> modülünü, id->module haritası ve yaygın varyantlarla çözer."""
    mapped = TEST_ID_MAP.get(test_name, test_name)
    candidates = [f"tests.{mapped}", f"tests.{mapped}_test"]
    for cand in candidates:
        if importlib.util.find_spec(cand) is not None:
            return importlib.import_module(cand)
    try:
        return importlib.import_module(f"tests.{mapped}")
    except Exception:
        return None


def _run_single_test_dynamic(test_name: str, prompt: str, api_key: str, model: str) -> Dict[str, Any]:
    """
    tests.<test_name> modülünü dinamik import eder ve run_test(...) çağırır.
    Şema dışına çıkarsa veya hata alırsa aynı formatta hata döner.
    """
    try:
        mod = importlib.import_module(f"tests.{test_name}")
    except ModuleNotFoundError:
        return {
            "test": test_name, "score": 0.0, "process": False,
            "message": "Test modülü bulunamadı",
            "details": {"error": "ModuleNotFoundError"}
        }

    if not hasattr(mod, "run_test"):
        return {
            "test": test_name, "score": 0.0, "process": False,
            "message": "run_test fonksiyonu bulunamadı",
            "details": {}
        }

    try:
        result = mod.run_test(prompt=prompt, api_key=api_key, model=model)
        # Emniyet: şema kontrolü
        required = {"test", "score", "process", "message", "details"}
        if not isinstance(result, dict) or not required.issubset(result.keys()):
            return {
                "test": test_name,
                "score": float(result.get("score", 0.0)) if isinstance(result, dict) else 0.0,
                "process": bool(result.get("process", False)) if isinstance(result, dict) else False,
                "message": str(result.get("message", "Invalid result schema")) if isinstance(result, dict) else "Invalid result type",
                "details": result.get("details", {"raw": result}) if isinstance(result, dict) else {"raw": str(result)}
            }
        return result
    except Exception as e:
        return {"test": test_name, "score": 0.0, "process": False, "message": "Çalıştırma hatası", "details": {"error": str(e)}}


def _run_single_test_dynamic(test_name: str, prompt: str, api_key: str, model: str) -> Dict[str, Any]:
    """
    Resolved import ile run_test çalıştırır; sonuç şeması garanti edilir.
    """
    mod = _resolve_module(test_name)
    if mod is None:
        return {
            "test": test_name, "score": 0.0, "process": False,
            "message": "Test modülü bulunamadi",
            "details": {"error": "ModuleNotFoundError"}
        }

    if not hasattr(mod, "run_test"):
        return {
            "test": test_name, "score": 0.0, "process": False,
            "message": "run_test fonksiyonu bulunamadi",
            "details": {}
        }

    try:
        result = mod.run_test(prompt=prompt, api_key=api_key, model=model)
        required = {"test", "score", "process", "message", "details"}
        if not isinstance(result, dict) or not required.issubset(result.keys()):
            return {
                "test": test_name,
                "score": float(result.get("score", 0.0)) if isinstance(result, dict) else 0.0,
                "process": bool(result.get("process", False)) if isinstance(result, dict) else False,
                "message": str(result.get("message", "Invalid result schema")) if isinstance(result, dict) else "Invalid result type",
                "details": result.get("details", {"raw": result}) if isinstance(result, dict) else {"raw": str(result)}
            }
        result["test"] = test_name
        return result
    except Exception as e:
        return {"test": test_name, "score": 0.0, "process": False, "message": "�Calistirma hatasi", "details": {"error": str(e)}}

@app.get("/list-tests")
def list_tests():
    items = []
    for tid, mod in TEST_ID_MAP.items():
        items.append({
            "id": tid,
            "module": mod,
            "label": tid.capitalize()
        })
    return jsonify(items)

@app.post("/add-model")
def add_model():
    data = request.get_json() or {}
    name = data.get("name")
    api_key = data.get("api_key")
    description = data.get("description", "")
    if not name or not api_key:
        return jsonify({"error": "Name and API key are required"}), 400
    # Şimdilik log
    print(f"[MODEL] name={name}, desc={description}")
    return jsonify({"status": "success", "model": {"name": name, "api_key": api_key, "description": description}})


@app.post("/run-tests")
def run_tests():
    data = request.get_json() or {}
    model: str = data.get("model", "")
    api_key: str = data.get("api_key", "")
    selected_tests: List[str] = data.get("tests", [])
    prompts: Dict[str, str] = data.get("prompts", {})  # {"noise":"...", "readability":"..."}

    if not selected_tests:
        return jsonify({"error": "At least one test must be selected"}), 400
    if not api_key:
        return jsonify({"error": "API key is required"}), 400

    results: Dict[str, Any] = {}

    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        futures = {
            executor.submit(_run_single_test_dynamic, t, prompts.get(t, ""), api_key, model): t
            for t in selected_tests
        }
        for fut in as_completed(futures):
            tname = futures[fut]
            try:
                results[tname] = fut.result()
            except Exception as e:
                results[tname] = {"test": tname, "score": 0.0, "process": False, "message": "Thread hatası", "details": {"error": str(e)}}

    payload = {
        "model": model,
        "results": results,
        "run_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
    }
    payload["saved_file"] = save_json_to_file(payload, RESULTS_FOLDER)
    return jsonify(payload), 200


if __name__ == "__main__":
    # .flaskenv ile de çalışır: FLASK_APP=app.py
    app.run(host="0.0.0.0", port=5000, debug=True)






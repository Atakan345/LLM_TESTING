# backend/app.py
import os
import json
import importlib
import importlib.util
from datetime import datetime
from typing import Any, Dict, List, Optional
from inspect import signature, Parameter
from pathlib import Path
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


def _resolve_module(test_name: str):
    """Resolve tests.<name> using discovery and common variants."""
    reg = _discover_tests()
    mapped = reg.get(test_name, test_name)
    base = str(mapped)
    candidates = [base if base.startswith("tests.") else f"tests.{base}"]
    tail = candidates[0].split(".")[-1]
    if not tail.endswith("_test"):
        candidates.append(candidates[0] + "_test")
    for cand in candidates:
        try:
            if importlib.util.find_spec(cand) is not None:
                return importlib.import_module(cand)
        except Exception:
            continue
    return None


def _run_single_test_dynamic2(test_name: str, prompt: str, api_key: str, model: str, extra_opts: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Resolved import ile run_test calistirir; sonuc semasi garanti edilir."""
    mod = _resolve_module(test_name)
    if mod is None:
        return {
            "test": test_name, "score": 0.0, "process": False,
            "message": "Test modulu bulunamadi",
            "details": {"error": "ModuleNotFoundError"}
        }
    if not hasattr(mod, "run_test"):
        return {
            "test": test_name, "score": 0.0, "process": False,
            "message": "run_test fonksiyonu bulunamadi",
            "details": {}
        }
    try:
        extra = extra_opts or {}
        try:
            sig = signature(mod.run_test)
            accepts_kwargs = any(p.kind == Parameter.VAR_KEYWORD for p in sig.parameters.values())
            if accepts_kwargs and extra:
                result = mod.run_test(prompt=prompt, api_key=api_key, model=model, **extra)
            else:
                result = mod.run_test(prompt=prompt, api_key=api_key, model=model)
        except TypeError:
            result = mod.run_test(prompt=prompt, api_key=api_key, model=model)
        required = {"test", "score", "process", "message", "details"}
        if not isinstance(result, dict) or not required.issubset(result.keys()):
            return _normalize_result(test_name, result)
        result["test"] = test_name
        return _normalize_result(test_name, result)
    except Exception as e:
        return {"test": test_name, "score": 0.0, "process": False, "message": "Calistirma hatasi", "details": {"error": str(e)}}

# Frontend test IDs mapped to Python modules
TEST_ID_MAP: Dict[str, str] = {
    "noise": "noise_test",
    "readability": "readability",
}

# Lazy registry (discovery will populate on first use)
_TEST_REGISTRY: Optional[Dict[str, str]] = None

def _discover_tests() -> Dict[str, str]:
    """Scan backend/tests for modules exposing run_test and build id->module map."""
    global _TEST_REGISTRY
    if _TEST_REGISTRY is not None:
        return _TEST_REGISTRY

    # Start with the seeded map
    registry: Dict[str, str] = dict(TEST_ID_MAP)

    tests_dir = Path(__file__).parent / "tests"
    if tests_dir.exists():
        for p in tests_dir.glob("*.py"):
            if p.name in {"__init__.py", "common.py"}:
                continue
            stem = p.stem  # e.g., noise_test
            # Candidate import names
            candidates = (f"tests.{stem}", f"tests.{stem}_test")
            for cand in candidates:
                try:
                    spec = importlib.util.find_spec(cand)
                except Exception:
                    spec = None
                if spec is None:
                    continue
                try:
                    mod = importlib.import_module(cand)
                except Exception:
                    continue
                if hasattr(mod, "run_test"):
                    tid = stem.replace("_test", "")
                    registry.setdefault(tid, cand)
                    break

    _TEST_REGISTRY = registry
    return registry

def _normalize_result(test_name: str, raw: Any) -> Dict[str, Any]:
    """Force stable result schema for FE consumption."""
    base = {"test": test_name, "score": 0.0, "process": False, "message": "", "details": {}}
    if not isinstance(raw, dict):
        base["message"] = "Invalid result type"
        base["details"] = {"raw": str(raw)}
        return base
    score = raw.get("score", 0.0)
    try:
        score = float(score)
    except Exception:
        score = 0.0
    score = max(0.0, min(1.0, score))
    process = bool(raw.get("process", False))
    message = str(raw.get("message", ""))
    details = raw.get("details", {})
    if not isinstance(details, dict):
        details = {"value": details}
    base.update({"score": score, "process": process, "message": message, "details": details})
    return base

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
    reg = _discover_tests()
    items = []
    for tid, module_path in reg.items():
        items.append({
            "id": tid,
            "module": module_path,
            "label": tid.replace("_", " ").title(),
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
            executor.submit(_run_single_test_dynamic2, t, prompts.get(t, ""), api_key, model, {}): t
            for t in selected_tests
        }
        for fut in as_completed(futures):
            tname = futures[fut]
            try:
                results[tname] = _normalize_result(tname, fut.result())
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






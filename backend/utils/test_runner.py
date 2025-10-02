# utils/test_runner.py
from concurrent.futures import ThreadPoolExecutor, as_completed
from utils.test_module_loader import load_test_module

import threading
import time

def execute_test(module, test_name: str, prompt, model: str, api_key: str, url: str, sentence_count: int = None, base_seed: int | None = None):
    print(f"[START] {test_name} on {threading.current_thread().name} at {time.strftime('%X')}")
    
    # Pass sentence_count to the test if it's provided
    if hasattr(module, 'run_test_with_count') and sentence_count is not None:
        result = module.run_test_with_count(prompt, api_key, model, url, sentence_count)
    else:
        if base_seed is not None:
            try:
                result = module.run_test(prompt, api_key, model, url, base_seed=base_seed)
            except TypeError:
                result = module.run_test(prompt, api_key, model, url)
        else:
            result = module.run_test(prompt, api_key, model, url)

    print(f"[END] {test_name} on {threading.current_thread().name} at {time.strftime('%X')}")
    return result


def run_single_test(test_name: str, prompts: dict, sentence_counts: dict, model: str, api_key: str, url: str, tests_folder: str):
    """Modülü yükler ve execute_test çağırır, hata yönetimi içerir"""
    module = load_test_module(test_name, tests_folder)
    if module is None:
        return {
            "test": test_name,
            "score": 0,
            "process": False,
            "message": f"Module {test_name} not found or invalid",
            "details": {}
        }

    try:
        prompt_entry = prompts.get(test_name, "")
        base_seed = None
        if isinstance(prompt_entry, dict):
            base_seed = prompt_entry.get("base_seed")
            prompt = prompt_entry.get("prompt", "")
        else:
            prompt = prompt_entry

        if base_seed is not None:
            try:
                base_seed = int(base_seed)
                if base_seed < 0:
                    base_seed = None
            except (TypeError, ValueError):
                base_seed = None

        if prompt is None:
            prompt = ""

        sentence_count = sentence_counts.get(test_name)
        return execute_test(module, test_name, prompt, model, api_key, url, sentence_count, base_seed=base_seed)
    except Exception as e:
        return {
            "test": test_name,
            "score": 0,
            "process": False,
            "message": f"Exception during test: {e}",
            "details": {}
        }

def run_tests_concurrently(tests: list, prompts: dict, sentence_counts: dict, model: str, api_key: str, url: str, max_workers: int, tests_folder: str):
    """Tüm testleri paralel olarak çalıştırır (gerektiği kadar thread açar)"""
    results = {}

    workers = min(max_workers, len(tests)) if tests else 0
    if workers == 0:
        return results

    start = time.perf_counter()  # ölçüm başı

    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_to_test = {
            executor.submit(run_single_test, t, prompts, sentence_counts, model, api_key, url, tests_folder): t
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
                    "message": f"Exception during test: {e}",
                    "details": {}
                }

    elapsed = time.perf_counter() - start
    print(f"[TOTAL ELAPSED] {elapsed:.2f} seconds for {len(tests)} tests")
    return results

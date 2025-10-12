# utils/test_runner.py
from concurrent.futures import ThreadPoolExecutor, as_completed
from backend.utils.test_module_loader import load_test_module

import threading
import time

def execute_test(module, test_name: str, prompt, model: str, api_key: str, url: str, sentence_count: int = None, base_seed: int | None = None, edit_rate: float | None = None):
    print(f"[START] {test_name} on {threading.current_thread().name} at {time.strftime('%X')}")
    
    # Pass sentence_count to the test if it's provided
    if hasattr(module, 'run_test_with_count') and sentence_count is not None:
        result = module.run_test_with_count(prompt, api_key, model, url, sentence_count)
        print(f"[END] {test_name} on {threading.current_thread().name} at {time.strftime('%X')}")
        return result

    # Prepare kwargs for tests that might accept them
    kwargs = {}
    if base_seed is not None:
        kwargs['base_seed'] = base_seed
    if edit_rate is not None and test_name == 'noise': # Only pass edit_rate to noise test
        kwargs['edit_rate'] = edit_rate

    # Call run_test with dynamic arguments
    # This avoids TypeError if the function doesn't accept the extra args
    try:
        result = module.run_test(prompt, api_key, model, url, **kwargs)
    except TypeError:
        # Fallback for tests that don't accept kwargs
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
        edit_rate = None

        if isinstance(prompt_entry, dict):
            if test_name == 'summarization':
                prompt = prompt_entry
            else:
                prompt = prompt_entry.get("prompt", "")
            # Safely extract and validate base_seed
            try:
                seed_val = prompt_entry.get("base_seed")
                if seed_val is not None:
                    parsed_seed = int(seed_val)
                    if parsed_seed >= 0:
                        base_seed = parsed_seed
            except (TypeError, ValueError):
                pass # Ignore invalid seed

            # Safely extract and validate edit_rate for noise test
            if test_name == 'noise':
                try:
                    rate_val = prompt_entry.get("edit_rate")
                    if rate_val is not None:
                        parsed_rate = float(rate_val)
                        if 0.0 <= parsed_rate <= 1.0:
                            edit_rate = parsed_rate
                except (TypeError, ValueError):
                    pass # Ignore invalid rate
        else:
            prompt = prompt_entry

        if prompt is None:
            prompt = ""

        sentence_count = sentence_counts.get(test_name)
        return execute_test(module, test_name, prompt, model, api_key, url, sentence_count, base_seed=base_seed, edit_rate=edit_rate)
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

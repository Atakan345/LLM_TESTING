# utils/test_module_loader.py
import importlib

def get_module_path(test_name: str, tests_folder: str) -> str:
    # Modülün import path'ini döndürür
    # !!!Dosya isimleri hepsi test_<name>.py formatında olmalı!!!
    return f"{tests_folder}.test_{test_name}"

def load_test_module(test_name: str, tests_folder: str):
    """
    Test modülünü import eder ve doğrular.
    Bulunamazsa veya run_test yoksa None döner.
    """
    try:
        module_path = get_module_path(test_name, tests_folder)
        module = importlib.import_module(module_path)

        if not hasattr(module, "run_test"):
            raise AttributeError(f"{module_path} does not have a run_test function")

        return module
    except Exception as e:
        print(f"Error loading {test_name}: {e}")
        return None

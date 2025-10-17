# utils/test_module_loader.py
import importlib
import os


def _normalize_tests_folder(raw: str | None) -> str:
    """
    Normalize the tests folder value coming from environment variables so that it
    always points at the backend.tests package. Accepts a variety of notations:

      - "" or None              -> backend.tests
      - "tests"                 -> backend.tests
      - "backend"               -> backend.tests
      - "backend.tests"         -> backend.tests
      - "backend/tests"         -> backend.tests
      - "something"             -> backend.something
      - "backend.something"     -> backend.something
    """
    normalized = (raw or "").strip()
    if not normalized:
        return "backend.tests"

    normalized = normalized.replace(os.sep, ".").replace("/", ".").strip(".")

    if normalized in {"tests", "backend"}:
        return "backend.tests"

    if not normalized.startswith("backend."):
        normalized = f"backend.{normalized}"

    return normalized


def get_module_path(test_name: str, tests_folder: str) -> str:
    # Dosya isimleri test_<name>.py formatinda olmali
    base = _normalize_tests_folder(tests_folder)
    return f"{base}.test_{test_name}"


def load_test_module(test_name: str, tests_folder: str):
    """
    Test modulunu import eder ve dogrular.
    Bulunamazsa veya run_test yoksa None d�ner.
    """
    try:
        module_path = get_module_path(test_name, tests_folder)
        module = importlib.import_module(module_path)

        if not hasattr(module, "run_test"):
            raise AttributeError(f"{module_path} does not have a run_test function")

        return module
    except Exception as e:  # pylint: disable=broad-except
        print(f"Error loading {test_name}: {e}")
        return None

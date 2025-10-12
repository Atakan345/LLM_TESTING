"""checking for tests module not found error """
import importlib

TESTS_FOLDER = "backend.tests"
test_name = "readability"

try:
    module = importlib.import_module(f"{TESTS_FOLDER}.{test_name}")
    print("Module loaded:", module)
    print("run_test function:", getattr(module, "run_test", None))
except Exception as e:
    print("Error:", e)

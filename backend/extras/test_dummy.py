import time

def run_test(prompt: str, api_key: str, model: str, url: str):
    print(f"[DUMMY] Running with prompt='{prompt}'")
    time.sleep(5)  # her test 5 sn sürsün
    return {
        "test": "dummy",
        "score": 1.0,
        "process": True,
        "message": "Dummy test completed",
        "details": {}
    }
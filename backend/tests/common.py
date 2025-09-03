# backend/tests/common.py
from __future__ import annotations
from typing import Any, Dict


def wrap_result(test_name: str, score: float, process: bool, message: str, details: Dict[str, Any] ,model:str = "Unknown") -> Dict[str, Any]:
    return {
        "summary": {
            "test": test_name,
            "score": float(score),
            "process": bool(process),
            "message": str(message),
            "model": model,
        },
        "details": details if isinstance(details, dict) else {"value": details}
    }


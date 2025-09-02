"""
Common helpers for backend tests.

Currently provides a tiny `wrap_result` utility to standardize the
JSON response schema expected by the backend when returning test
results.
"""

from typing import Any, Dict


def wrap_result(*, test_name: str, score: float, process: bool, message: str, details: Dict[str, Any]) -> Dict[str, Any]:
    """Standard result envelope used by backend tests.

    Keys
    - test_name: Identifier of the test (e.g., "readability").
    - score: Primary numeric score for sorting/aggregation.
    - process: Success flag.
    - message: Status or error message.
    - details: Arbitrary details payload for the UI.
    """
    return {
        "test_name": test_name,
        "score": score,
        "process": process,
        "message": message,
        "details": details,
    }


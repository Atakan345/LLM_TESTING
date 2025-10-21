"""
Utilities for persisting and retrieving test run results.

The UI expects a normalized shape for displaying results. We therefore store the
raw per-test payload as returned by the runner as well as a pre-computed view
mirroring what the frontend consumes.
"""
from __future__ import annotations

import datetime as _dt
import logging
import os
from typing import Any, Dict, Iterable, List, Mapping

from pymongo.collection import Collection

from backend.core.db import get_db

logger = logging.getLogger(__name__)

_COLLECTION_NAME = os.getenv("RESULTS_COLLECTION", "test_results")


def _get_collection() -> Collection:
    db = get_db()
    return db[_COLLECTION_NAME]


def _numpy_item(value: Any) -> Any:
    """Convert numpy scalar types to plain Python values if numpy is available."""
    try:
        import numpy as np  # type: ignore
    except ImportError:  # pragma: no cover - numpy optional at runtime
        return value

    if isinstance(value, np.generic):
        return value.item()
    return value


def _bson_safe(value: Any) -> Any:
    """
    Recursively convert values so they can be serialized by PyMongo.

    Handles numpy scalar types and ensures nested mappings / iterables are processed.
    """
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    if isinstance(value, (list, tuple, set)):
        return [_bson_safe(v) for v in value]

    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for key, val in value.items():
            # MongoDB field names cannot contain dots or start with $
            safe_key = str(key).replace(".", "_")
            if safe_key.startswith("$"):
                safe_key = safe_key.replace("$", "USD_", 1)
            out[safe_key] = _bson_safe(val)
        return out

    if isinstance(value, _dt.datetime):
        return value

    converted = _numpy_item(value)
    if converted is value:
        return str(value)
    return _bson_safe(converted)


def _build_results_view(raw_results: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Transform the runner payload into the shape that the frontend consumes.
    """
    details: List[Dict[str, Any]] = []

    for entry in raw_results.values():
        summary = entry.get("summary", {}) if isinstance(entry, Mapping) else {}
        detail = {
            "name": summary.get("test", "Unknown Test"),
            "score": summary.get("score"),
            "process": summary.get("process"),
            "message": summary.get("message") or "N/A",
            "details": entry.get("details", {}) if isinstance(entry, Mapping) else {},
            "model": summary.get("model") or "Unknown",
            "summary": summary,
        }
        details.append(detail)

    passed = [
        d["name"]
        for d in details
        if isinstance(d.get("message"), str) and "success" in d["message"].lower()
    ]
    failed = [
        d["name"]
        for d in details
        if d["name"] not in passed
    ]

    model_name = details[0]["model"] if details else "Unknown"

    return {
        "summary": {
            "modelName": model_name,
            "passed": passed,
            "failed": failed,
        },
        "details": details,
    }


def persist_test_run(
    *,
    model: str,
    tests: Iterable[str],
    raw_results: Mapping[str, Any],
    generation: Mapping[str, Any] | None = None,
    prompts: Mapping[str, Any] | None = None,
    sentence_counts: Mapping[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Store a completed test run in MongoDB.

    Returns a lightweight representation that can be echoed back to the caller.
    """
    collection = _get_collection()
    view_payload = _build_results_view(raw_results)

    doc: Dict[str, Any] = {
        "model": model,
        "tests": list(tests),
        "raw_results": _bson_safe(raw_results),
        "view": view_payload,
        "generation": _bson_safe(generation or {}),
        "prompts": _bson_safe(prompts or {}),
        "sentence_counts": _bson_safe(sentence_counts or {}),
        "created_at": _dt.datetime.utcnow(),
    }

    result = collection.insert_one(doc)

    return {
        "id": str(result.inserted_id),
        "created_at": doc["created_at"].isoformat() + "Z",
        "model": model,
        "tests": list(tests),
        "view": view_payload,
    }


def fetch_recent_runs(limit: int = 5) -> List[Dict[str, Any]]:
    """
    Retrieve the most recent persisted runs ordered by newest first.
    """
    collection = _get_collection()
    cursor = collection.find({}, {"view": 1, "model": 1, "tests": 1, "created_at": 1}).sort("created_at", -1)

    if limit is not None and limit > 0:
        cursor = cursor.limit(limit)

    runs: List[Dict[str, Any]] = []
    for doc in cursor:
        created_at = doc.get("created_at")
        created_at_str = created_at.isoformat() + "Z" if isinstance(created_at, _dt.datetime) else None
        runs.append(
            {
                "id": str(doc.get("_id")),
                "model": doc.get("model"),
                "tests": doc.get("tests", []),
                "created_at": created_at_str,
                "view": doc.get("view") or {},
            }
        )

    return runs

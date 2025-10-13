"""
Utilities for curated summarization evaluation datasets.

The module centralizes metadata (dataset catalog) and sample loading so both
pytest suites and the UI/backend can offer a consistent experience:

1. List available datasets (with descriptions for UI dropdowns).
2. Inspect sample previews before submitting a full prompt to the LLM.
3. Load full source/summary pairs when running metric-based evaluations.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


# File system layout ---------------------------------------------------------
DATA_ROOT = Path(__file__).parent / "data" / "summarization"
METADATA_PATH = DATA_ROOT / "metadata.json"


# Exceptions -----------------------------------------------------------------
class SummarizationDatasetError(RuntimeError):
    """Raised when metadata or sample files are missing or malformed."""


@dataclass(frozen=True)
class DatasetInfo:
    """Snapshot of dataset metadata exposed to the UI/backend."""

    id: str
    title: str
    description: str
    samples_path: str
    language: str
    domain: str
    default_sample_limit: int
    sample_count: int
    thresholds: Optional[Dict[str, float]] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "language": self.language,
            "domain": self.domain,
            "default_sample_limit": self.default_sample_limit,
            "sample_count": self.sample_count,
            "thresholds": self.thresholds,
        }


# Metadata loading -----------------------------------------------------------
@lru_cache(maxsize=1)
def _load_metadata() -> List[Dict[str, Any]]:
    if not METADATA_PATH.exists():
        raise SummarizationDatasetError(f"Metadata file missing: {METADATA_PATH}")
    try:
        data = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise SummarizationDatasetError(f"Failed to parse {METADATA_PATH}: {err}") from err

    if not isinstance(data, list):
        raise SummarizationDatasetError("Metadata root must be a list.")
    return data


def _resolve_samples_path(entry: Dict[str, Any]) -> Path:
    path_str = entry.get("samples_path")
    if not isinstance(path_str, str):
        raise SummarizationDatasetError("Metadata entry missing samples_path string.")
    path = Path(path_str)
    if path.is_absolute():
        return path

    if path.parts and path.parts[0] == "backend":
        project_root = Path(__file__).resolve().parents[2]
        return project_root / path

    return METADATA_PATH.parent / path


def _read_samples(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        raise SummarizationDatasetError(f"Sample file missing: {path}")
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as err:
                raise SummarizationDatasetError(f"Invalid JSONL row in {path}: {err}") from err
            rows.append(row)
    if not rows:
        raise SummarizationDatasetError(f"Sample file is empty: {path}")
    return rows


# Public helpers -------------------------------------------------------------
@lru_cache(maxsize=None)
def get_dataset_catalog() -> Dict[str, DatasetInfo]:
    """Returns dataset metadata keyed by dataset id with sample counts."""
    catalog: Dict[str, DatasetInfo] = {}
    for entry in _load_metadata():
        required_fields = {"id", "title", "description", "samples_path"}
        missing = [field for field in required_fields if not entry.get(field)]
        if missing:
            raise SummarizationDatasetError(
                f"Metadata entry is missing required fields: {missing}"
            )

        path = _resolve_samples_path(entry)
        samples = _read_samples(path)

        info = DatasetInfo(
            id=str(entry["id"]),
            title=str(entry["title"]),
            description=str(entry["description"]),
            samples_path=str(path),
            language=str(entry.get("language", "unknown")),
            domain=str(entry.get("domain", "unknown")),
            default_sample_limit=int(entry.get("default_sample_limit", len(samples))),
            sample_count=len(samples),
            thresholds=entry.get("thresholds"),
        )
        catalog[info.id] = info

        # Cache the sample list for later use
        _hydrate_cache(info.id, samples)
    return catalog


_SAMPLE_CACHE: Dict[str, tuple] = {}


def _hydrate_cache(dataset_id: str, rows: Iterable[Dict[str, Any]]) -> None:
    _SAMPLE_CACHE[dataset_id] = tuple(dict(row) for row in rows)


def _get_cached_samples(dataset_id: str) -> tuple:
    if dataset_id not in _SAMPLE_CACHE:
        raise SummarizationDatasetError(
            f"Samples for dataset '{dataset_id}' requested before catalog load."
        )
    return _SAMPLE_CACHE[dataset_id]


def list_datasets() -> List[Dict[str, Any]]:
    """Convenience wrapper for UI callers."""
    return [info.as_dict() for info in get_dataset_catalog().values()]


def list_sample_previews(dataset_id: str) -> List[Dict[str, Any]]:
    """Returns id/title/preview entries for UI selection."""
    samples = load_samples(dataset_id)
    previews: List[Dict[str, Any]] = []
    for sample in samples:
        previews.append(
            {
                "id": sample.get("id"),
                "title": sample.get("title") or sample.get("id"),
                "preview": sample.get("preview")
                or _truncate(sample.get("source_text") or sample.get("text") or "", 160),
                "has_reference": bool(sample.get("reference_summary") or sample.get("summary")),
            }
        )
    return previews


def load_samples(dataset_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Loads sample dictionaries.

    When dataset_id is None the method concatenates all datasets so pytest
    parametrisation can iterate over a combined pool.
    """
    catalog = get_dataset_catalog()
    if dataset_id is None:
        rows: List[Dict[str, Any]] = []
        for did in catalog:
            rows.extend(load_samples(did))
        return rows

    if dataset_id not in catalog:
        raise SummarizationDatasetError(f"Unknown dataset id: {dataset_id}")

    cached_rows = _get_cached_samples(dataset_id)
    return [dict(row) for row in cached_rows]


def load_sample(dataset_id: str, sample_id: str) -> Dict[str, Any]:
    for sample in load_samples(dataset_id):
        if sample.get("id") == sample_id:
            return sample
    raise SummarizationDatasetError(
        f"Sample '{sample_id}' was not found in dataset '{dataset_id}'."
    )


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."
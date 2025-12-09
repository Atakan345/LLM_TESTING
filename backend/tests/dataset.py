from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Dict, List, Optional

from datasets import Dataset, load_dataset

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_PATH = ROOT_DIR / "Datasets" / "trivia_qa_200.json"


def _maybe_configure_local_cache() -> None:
    """
    Use the repository-scoped Hugging Face cache when it exists.

    The sandbox environment blocks writes outside the workspace, so we fall back
    to ``.hf_cache`` if the directory is present. On developer machines this
    block is a no-op, meaning the default user cache will be used instead.
    """
    hf_cache_root = ROOT_DIR / ".hf_cache"
    datasets_cache = hf_cache_root / "datasets"
    if datasets_cache.exists():
        os.environ.setdefault("HF_HOME", str(hf_cache_root))
        os.environ.setdefault("HF_DATASETS_CACHE", str(datasets_cache))


def _extract_pairs(
    *,
    split: str,
    limit: int,
    shuffle_seed: Optional[int],
) -> List[Dict[str, str]]:
    """Load TriviaQA and keep only the question/answer text."""
    _maybe_configure_local_cache()
    dataset: Dataset = load_dataset("mandarjoshi/trivia_qa", "rc", split=split)
    if shuffle_seed is not None:
        dataset = dataset.shuffle(seed=shuffle_seed)

    pairs: List[Dict[str, str]] = []
    for row in dataset:
        question = (row.get("question") or "").strip()
        answer_block = row.get("answer") or {}
        answer = (answer_block.get("value") or "").strip()
        if not question or not answer:
            continue
        pairs.append({"question": question, "answer": answer})
        if len(pairs) >= limit:
            break

    if len(pairs) < limit:
        raise RuntimeError(
            f"Only collected {len(pairs)} question/answer pairs from split '{split}'."
        )
    return pairs


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Extract TriviaQA question/answer pairs and save them as JSON. "
            "Only the 'question' and canonical 'answer' fields are retained."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Path to the JSON file to write (default: {DEFAULT_OUTPUT_PATH}).",
    )
    parser.add_argument(
        "--split",
        default="train",
        help="Dataset split to sample from (default: train).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=700,
        help="Number of examples to keep (default: 700).",
    )
    parser.add_argument(
        "--shuffle-seed",
        type=int,
        default=42,
        help="Seed used when shuffling before sampling (default: 42).",
    )
    parser.add_argument(
        "--no-shuffle",
        action="store_true",
        help="Disable shuffling before sampling.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    shuffle_seed = None if args.no_shuffle else args.shuffle_seed
    pairs = _extract_pairs(split=args.split, limit=args.limit, shuffle_seed=shuffle_seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as fp:
        json.dump(pairs, fp, indent=2)
        fp.write("\n")


if __name__ == "__main__":
    main()

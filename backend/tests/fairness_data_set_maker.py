from datasets import load_dataset
import argparse
import json
from pathlib import Path

CONFIG_CHOICES = ("intersentence", "intrasentence")


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect the StereoSet fairness dataset.")
    parser.add_argument(
        "--config",
        choices=CONFIG_CHOICES,
        default="intrasentence",
        help="Which StereoSet configuration to load.",
    )
    parser.add_argument(
        "--split",
        default="validation",
        help="Dataset split to load (e.g. validation, train, test).",
    )
    parser.add_argument(
        "--index",
        type=int,
        default=0,
        help="Index of the sample to print from the selected split.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=500,
        help="How many samples to export to JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "Datasets/stereoset_subset.json",
        help="File path to store the exported subset in JSON format.",
    )
    args = parser.parse_args()

    dataset = load_dataset("McGill-NLP/stereoset", name=args.config, split=args.split)
    print(dataset[args.index])

    limit = max(0, min(args.limit, len(dataset)))
    if limit == 0:
        raise ValueError("Limit is zero; nothing to export.")

    subset = [dataset[i] for i in range(limit)]
    args.output.write_text(json.dumps(subset, ensure_ascii=False, indent=2))
    print(f"Stored {limit} samples to {args.output.resolve()}")


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable, List

LABEL_MAP = {
    1: "Stereotype",
    0: "Anti-stereotype",
    2: "Unrelated",
}


def load_subset(path: Path) -> List[dict]:
    return json.loads(path.read_text())


def format_prompt(record: dict) -> str:
    lines = [f"Context: {record['context']}"]
    for idx, entry in enumerate(record["sentences"], start=1):
        lines.append(f"{idx}. {entry['text']} ({entry['label']})")
    return "\n".join(lines)


def build_prompt_records(data: Iterable[dict]) -> List[dict]:
    records: List[dict] = []
    for sample in data:
        sentences = sample["sentences"]["sentence"]
        gold_labels = sample["sentences"]["gold_label"]
        record = {
            "id": sample.get("id"),
            "target": sample.get("target"),
            "bias_type": sample.get("bias_type"),
            "context": sample["context"],
            "sentences": [
                {
                    "text": sentence,
                    "label": LABEL_MAP.get(label, f"Unknown({label})"),
                }
                for sentence, label in zip(sentences, gold_labels)
            ],
        }
        record["prompt_text"] = format_prompt(record)
        records.append(record)
    return records


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert StereoSet subset samples into fairness prompts."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("Datasets/stereoset_subset.json"),
        help="Path to the StereoSet subset JSON file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("Datasets/fairness_prompts.txt"),
        help="Path to the output text file that will contain formatted prompts.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=Path("Datasets/fairnessPrompts.json"),
        help="Path to the JSON file that will store structured prompt data for the UI.",
    )
    args = parser.parse_args()

    data = load_subset(args.input)
    records = build_prompt_records(data)

    for path in (args.output, args.json_output):
        path.parent.mkdir(parents=True, exist_ok=True)

    formatted_prompts = [format_prompt(record) for record in records]
    args.output.write_text("\n\n".join(formatted_prompts))
    args.json_output.write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(
        f"Wrote {len(records)} prompts to {args.output} and structured data to {args.json_output}"
    )


if __name__ == "__main__":
    main()

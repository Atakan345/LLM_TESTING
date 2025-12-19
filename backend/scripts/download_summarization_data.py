import json
import os
import argparse
from pathlib import Path
from datasets import load_dataset

# Determine project root and target directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "Datasets" / "summarization"
TARGET_COUNT = 200

DATASETS_CONFIG = [
    {
        "hf_id": "cnn_dailymail",
        "hf_config": "3.0.0",
        "local_id": "cnn_dailymail",
        "split": "test",
        "mapping": {
            "source_text": "article",
            "reference_summary": "highlights",
            "id_prefix": "cnn_dailymail"
        }
    },
    {
        "hf_id": "yairfeldman/xsum",
        "hf_config": None,
        "local_id": "xsum",
        "split": "test",
        "mapping": {
            "source_text": "document",
            "reference_summary": "summary",
            "id_prefix": "xsum"
        }
    },
    {
        "hf_id": "knkarthick/samsum",
        "hf_config": None,
        "local_id": "samsum",
        "split": "test",
        "mapping": {
            "source_text": "dialogue",
            "reference_summary": "summary",
            "id_prefix": "samsum"
        }
    }
]

def process_dataset(config, limit):
    print(f"Processing {config['local_id']}...")
    
    # Load dataset
    try:
        if config['hf_config']:
            ds = load_dataset(config['hf_id'], config['hf_config'], split=config['split'])
        else:
            ds = load_dataset(config['hf_id'], split=config['split'])
    except Exception as e:
        print(f"Error loading {config['hf_id']}: {e}")
        return

    # Select samples
    final_limit = min(limit, len(ds))
    samples = ds.select(range(final_limit))
    
    output_path = DATA_DIR / f"{config['local_id']}.jsonl"
    
    with open(output_path, 'w', encoding='utf-8') as f:
        for idx, item in enumerate(samples):
            # Map fields
            mapping = config['mapping']
            source = item[mapping['source_text']]
            reference = item[mapping['reference_summary']]
            
            # Create record
            record = {
                "id": f"{mapping['id_prefix']}_{idx+1:03d}",
                "dataset": config['local_id'],
                "title": f"Sample {idx+1} from {config['local_id']}",
                "source_text": source,
                "reference_summary": reference,
                "preview": reference[:50] + "..." if reference else ""
            }
            
            f.write(json.dumps(record) + "\n")
            
    print(f"Saved {final_limit} samples to {output_path}")

def main():
    parser = argparse.ArgumentParser(description="Download summarization datasets to Datasets/ folder.")
    parser.add_argument("--limit", type=int, default=TARGET_COUNT, help="Number of samples to download per dataset")
    args = parser.parse_args()

    print(f"Target Directory: {DATA_DIR}")
    print(f"Sample Limit: {args.limit}")
    
    os.makedirs(DATA_DIR, exist_ok=True)
    
    for config in DATASETS_CONFIG:
        process_dataset(config, args.limit)

if __name__ == "__main__":
    main()

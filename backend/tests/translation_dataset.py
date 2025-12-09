"""
Utilities for translation evaluation datasets.
"""
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

# Path to the directory containing the generated JSON files
DATA_DIR = Path(__file__).resolve().parents[2] / "Datasets"

def list_datasets() -> List[Dict[str, Any]]:
    """
    Lists available translation datasets found in the backend/tests directory.
    Looks for files matching pattern: {source}_to_{target}.json
    """
    datasets = []
    for filename in os.listdir(DATA_DIR):
        if filename.endswith(".json") and "_to_" in filename and filename != "translation_dataset.json":
            # Parse filename like "de_to_en.json"
            try:
                name_part = filename.replace(".json", "")
                src, tgt = name_part.split("_to_")
                
                # Create a user-friendly title
                title = f"{src.upper()} -> {tgt.upper()}"
                
                datasets.append({
                    "id": name_part,
                    "title": title,
                    "description": f"Translation from {src.upper()} to {tgt.upper()} (WMT14)",
                    "source_lang": src,
                    "target_lang": tgt,
                    "filename": filename
                })
            except ValueError:
                continue
                
    return sorted(datasets, key=lambda x: x["id"])

def load_samples(dataset_id: str, limit: int = 500) -> List[Dict[str, Any]]:
    """
    Loads the first `limit` samples from the specified dataset.
    """
    filename = f"{dataset_id}.json"
    file_path = DATA_DIR / filename
    
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {filename}")
        
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    # Take only the first `limit` items
    samples = data[:limit]
    
    # Add an ID to each sample for frontend handling if not present
    for idx, sample in enumerate(samples):
        if "id" not in sample:
            sample["id"] = f"{dataset_id}-{idx}"
            
    return samples

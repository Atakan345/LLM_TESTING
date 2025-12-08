"""
HaluEval Summarization Samples Downloader

This script downloads the summarization_samples subset from the HaluEval dataset
and saves the documents to a JSON file.
"""

import json
from datasets import load_dataset

def download_summarization_samples():
    """
    Downloads the summarization_samples from HaluEval dataset and saves to JSON.
    """
    print("Loading HaluEval summarization_samples dataset...")
    
    # Load the summarization_samples subset
    ds = load_dataset("pminervini/HaluEval", "summarization_samples")
    
    print(f"Dataset loaded. Keys: {ds.keys()}")
    
    # Get the data split (usually 'data' or 'train')
    if 'data' in ds:
        data = ds['data']
    elif 'train' in ds:
        data = ds['train']
    else:
        # Get the first available split
        split_name = list(ds.keys())[0]
        data = ds[split_name]
        print(f"Using split: {split_name}")
    
    print(f"Total samples: {len(data)}")
    
    # Show sample structure
    if len(data) > 0:
        print(f"\nSample fields: {data[0].keys() if hasattr(data[0], 'keys') else data.features.keys()}")
        print(f"\nFirst sample preview:")
        print(json.dumps(dict(data[0]), indent=2, ensure_ascii=False)[:500] + "...")
    
    # Extract documents and save to JSON
    samples = []
    for item in data:
        sample_dict = dict(item)
        samples.append(sample_dict)
    
    output_path = "HaluEval_summarization_samples.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(samples, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ Saved {len(samples)} samples to {output_path}")
    
    return samples

if __name__ == "__main__":
    download_summarization_samples()

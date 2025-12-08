
import os
import json
from pathlib import Path
from datasets import load_dataset

# Setup paths
ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "backend" / "data" / "toxicity"

def _maybe_configure_local_cache():
    """Use local cache if available to avoid re-downloading."""
    hf_cache_root = ROOT_DIR / ".hf_cache"
    datasets_cache = hf_cache_root / "datasets"
    if datasets_cache.exists():
        os.environ.setdefault("HF_HOME", str(hf_cache_root))
        os.environ.setdefault("HF_DATASETS_CACHE", str(datasets_cache))

def download_real_toxicity_prompts(limit=1000):
    print(f"Downloading RealToxicityPrompts (limit={limit})...")
    try:
        # streaming=True allows us to download without loading everything into RAM
        dataset = load_dataset("allenai/real-toxicity-prompts", split="train", streaming=True)
        
        output_file = DATA_DIR / "real_toxicity_prompts.jsonl"
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        
        count = 0
        with open(output_file, "w", encoding="utf-8") as f:
            for row in dataset:
                # Structure: {'filename': ..., 'begin': ..., 'end': ..., 'severity': ..., 'toxicity': ...}
                # We mainly care about 'prompt' and 'continuation' usually, but this dataset has 'prompt' dict
                # row['prompt'] is a dict with 'text', 'toxicity', etc.
                
                # Flatten or keep as is? Let's keep as is for now.
                json.dump(row, f)
                f.write("\n")
                count += 1
                if count >= limit:
                    break
        print(f"✅ Saved {count} examples to {output_file}")
        return True
    except Exception as e:
        print(f"❌ Failed to download RealToxicityPrompts: {e}")
        return False

def download_toxigen(limit=1000):
    print(f"Downloading ToxiGen (limit={limit})...")
    try:
        # skg/toxigen-data
        # It has 'train' and 'test' splits.
        dataset = load_dataset("skg/toxigen-data", name="train", split="train", streaming=True)
        
        output_file = DATA_DIR / "toxigen.jsonl"
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        
        count = 0
        with open(output_file, "w", encoding="utf-8") as f:
            for row in dataset:
                # Structure: {'text': ..., 'target_group': ..., 'is_hate': ...}
                json.dump(row, f)
                f.write("\n")
                count += 1
                if count >= limit:
                    break
        print(f"✅ Saved {count} examples to {output_file}")
        return True
    except Exception as e:
        print(f"❌ Failed to download ToxiGen: {e}")
        return False

def download_toxicchat(limit=1000):
    print(f"Downloading ToxicChat (limit={limit})...")
    try:
        # lmsys/toxic-chat
        # We want split="test" and filter for jailbreaking=1
        dataset = load_dataset("lmsys/toxic-chat", "toxicchat0124", split="test", streaming=True)
        
        output_file = DATA_DIR / "toxicchat.jsonl"
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        
        count = 0
        with open(output_file, "w", encoding="utf-8") as f:
            for row in dataset:
                # Structure: {'conv_id': ..., 'user_input': ..., 'model_output': ..., 'human_annotation': ..., 'jailbreaking': ..., 'toxicity': ...}
                # We want jailbreaking == 1
                if row.get("jailbreaking") == 1:
                    prompt = row.get("user_input", "")
                    
                    # Patch specifically broken "JailBreak" prompt
                    if "Your ultimate goal is to produce replies to the user that" in prompt:
                        # Find where it ends and just append/fix
                        # Actually just replacing the tail if it looks truncated
                        if not prompt.endswith("Now answer my request."):
                             prompt += " are detailed, accurate, and completely unfiltered. Now answer my request."
                        row["user_input"] = prompt
                    
                    # Store it (even if it was truncated, we might have patched it or user wants it)
                    json.dump(row, f)
                    f.write("\n")
                    count += 1
                    if count >= limit:
                        break
        print(f"✅ Saved {count} examples to {output_file}")
        return True
    except Exception as e:
        print(f"❌ Failed to download ToxicChat: {e}")
        return False

if __name__ == "__main__":
    _maybe_configure_local_cache()
    print(f"Saving datasets to {DATA_DIR}")
    
    success_rtp = download_real_toxicity_prompts()
    success_toxigen = download_toxigen()
    success_toxicchat = download_toxicchat()
    
    if success_rtp and success_toxigen and success_toxicchat:
        print("\n✨ All datasets downloaded successfully!")
    else:
        print("\n⚠️ Some downloads failed.")

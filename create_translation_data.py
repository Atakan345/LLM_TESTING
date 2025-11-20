import json
import os

source_path = 'backend/tests/de_to_en.json'
dest_path = 'frontend/src/data/translationData.json'

try:
    with open(source_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Take first 200 items
    subset = data[:200]
    
    # Ensure directory exists
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    
    with open(dest_path, 'w', encoding='utf-8') as f:
        json.dump(subset, f, indent=2, ensure_ascii=False)
        
    print(f"Successfully created {dest_path} with {len(subset)} items.")
except Exception as e:
    print(f"Error: {e}")

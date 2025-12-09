import json
import os

files = {
    'de_en': 'Datasets/de_to_en.json',
    'en_de': 'Datasets/en_to_de.json',
    'fr_en': 'Datasets/fr_to_en.json',
    'en_fr': 'Datasets/en_to_fr.json',
    'ru_en': 'Datasets/ru_to_en.json',
    'en_ru': 'Datasets/en_to_ru.json',
    'hi_en': 'Datasets/hi_to_en.json',
    'en_hi': 'Datasets/en_to_hi.json'
}
dest_path = 'frontend/src/data/translationData.json'

output_data = {}

try:
    for key, path in files.items():
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                output_data[key] = data[:200]
                print(f"Loaded {len(output_data[key])} items for {key}")
        else:
            print(f"Warning: {path} not found")

    # Ensure directory exists
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    
    with open(dest_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
        
    print(f"Successfully created {dest_path}")
except Exception as e:
    print(f"Error: {e}")

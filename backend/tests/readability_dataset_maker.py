from datasets import load_dataset
import json
import random

# 1. OneStopEnglish test split'ini indir
test_ds = load_dataset("SetFit/onestop_english", split="test")

# 2. Rastgele 500 örnek seç (yeterli kayıt yoksa tamamını al)
sample_size = 500
test_ds_list = list(test_ds)
available = len(test_ds_list)
actual_sample_size = min(sample_size, available)
if available < sample_size:
    print(f"Uyarı: Test veri setinde sadece {available} kayıt var, tamamı kullanılacak.")
sampled_data = random.sample(test_ds_list, actual_sample_size)

# 3. JSON dosyasına kaydet
from pathlib import Path
output_path = Path(__file__).resolve().parents[2] / "Datasets/onestopenglish_test_500.json"

with open(output_path, "w", encoding="utf-8") as f:
    for item in sampled_data:
        json.dump(item, f, ensure_ascii=False)
        f.write("\n")

print(f"✓ {actual_sample_size} satır {output_path} dosyasına kaydedildi.")

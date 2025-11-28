import json
from datasets import load_dataset

# 1. Dataseti Yükle (Sadece test kısmını alıyoruz)
dataset = load_dataset("EdinburghNLP/xsum", split="test", revision="refs/convert/parquet")

# 2. Temizleme Fonksiyonu (Gereksiz [SN] etiketlerini temizler)
def clean_text(text):
    return text.replace("[SN]", "").strip()

# 3. JSON Formatına Dönüştürme
output_data = []

# Bütün örnekleri alalım
for item in dataset:
    entry = {
        "id": item["id"],
        # document -> source_text
        "source_text": clean_text(item["document"]),
        # summary -> gold_summary
        "gold_summary": item["summary"] 
    }
    output_data.append(entry)

# 4. Dosyayı Kaydetme
with open("xsum_input_for_hallucination_test.json", "w", encoding="utf-8") as f:
    json.dump(output_data, f, ensure_ascii=False, indent=4)

print(f"{len(output_data)} adet veri JSON olarak kaydedildi.")
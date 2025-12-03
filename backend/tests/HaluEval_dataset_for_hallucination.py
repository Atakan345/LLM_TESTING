import json
from datasets import load_dataset

def download_full_halueval():
    output_filename = "HaluEval_dataset.json"
    print("Datasetin TAMAMI Hugging Face sunucularından indiriliyor...")
    print("Bu işlem internet hızınıza göre biraz zaman alabilir, lütfen bekleyin.")

    try:
        # HaluEval'in Dialogue setini yüklüyoruz
        dataset = load_dataset("pminervini/HaluEval", "dialogue", split="data")
    except Exception as e:
        print(f"İndirme hatası: {e}")
        return

    total_count = len(dataset)
    print(f"Toplam {total_count} adet veri bulundu. İşleniyor...")

    full_data = []

    # Tüm veriyi döngüye alıyoruz (Sınır yok)
    for item in dataset:
        # İstediğiniz temiz format
        data_point = {
            "knowledge": item.get("knowledge", ""),
            "question": "", # Dialogue setinde 'question' ayrı bir alan değil, history içinde.
            "right_answer": item.get("right_response", ""),
            "hallucinated_answer": item.get("hallucinated_response", ""),
            "dialogue_history": item.get("dialogue_history", "")
        }
        full_data.append(data_point)

    # Dosyayı kaydetme
    print(f"Veriler '{output_filename}' dosyasına yazılıyor...")
    with open(output_filename, "w", encoding="utf-8") as f:
        json.dump(full_data, f, ensure_ascii=False, indent=2)

    print(f"BAŞARILI! Tüm veriler ({total_count} adet) '{output_filename}' dosyasına kaydedildi.")

if __name__ == "__main__":
    download_full_halueval()
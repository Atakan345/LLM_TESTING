from datasets import load_dataset

# 1. Dataset'i Hugging Face'ten yükle
# "3.0.0" versiyonu en yaygın kullanılan versiyondur.
print("Dataset indiriliyor...")
dataset = load_dataset("cnn_dailymail", "3.0.0")

# 2. İstediğin bölümü (train, validation veya test) seç ve JSON'a çevir
# Train seti çok büyüktür, deneme yapmak için önce 'test' setini indirebilirsin.

# Test setini kaydetmek için:
dataset['test'].to_json("cnn_dailymail_test.json")

# Validation setini kaydetmek için:
dataset['validation'].to_json("cnn_dailymail_validation.json")

# Eğitim (Train) setini kaydetmek için (UYARI: Dosya boyutu büyük olacaktır, ~1GB+):
# dataset['train'].to_json("cnn_dailymail_train.json")

print("İşlem tamamlandı! Dosyalar kaydedildi.")
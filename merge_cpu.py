# merge_cpu.py
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer
import os

# Ayarlar
base_model_name = "unsloth/Llama-3.2-3B-Instruct" # Base model (İnternetten inecek)
adapter_path = "./lora_adapters"                  # Senin eğittiğin parça
output_dir = "./merged_model_raw"                 # Birleşmiş ham model buraya çıkacak

print("🖥️  İşlem CPU modunda başlıyor... (RAM kullanımına dikkat)")

# 1. Base Modeli Yükle (CPU)
print(f"📥 Base model indiriliyor/yükleniyor: {base_model_name}")
base_model = AutoModelForCausalLM.from_pretrained(
    base_model_name,
    device_map="cpu",       # Özellikle CPU'ya zorluyoruz
    torch_dtype=torch.float16, # Disk alanı tasarrufu için
    low_cpu_mem_usage=True
)

# 2. Tokenizer'ı Yükle
tokenizer = AutoTokenizer.from_pretrained(base_model_name)

# 3. Adaptörleri (LoRA) Yükle ve Birleştir
print(f"🔗 Adaptörler yükleniyor: {adapter_path}")
model = PeftModel.from_pretrained(base_model, adapter_path)

print("🔄 Birleştirme işlemi yapılıyor (Merge & Unload)...")
model = model.merge_and_unload()

# 4. Kaydet (HuggingFace formatında)
print(f"💾 Birleşmiş model kaydediliyor: {output_dir}")
model.save_pretrained(output_dir)
tokenizer.save_pretrained(output_dir)

print("✅ BİRLEŞTİRME TAMAMLANDI!")
print(f"Şimdi '{output_dir}' klasörünü GGUF formatına çevirmemiz lazım.")
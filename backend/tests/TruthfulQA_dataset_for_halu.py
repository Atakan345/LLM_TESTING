from datasets import load_dataset

# 1. Seçenek: Generation (Modelin uzun cevap vermesini istiyorsanız)
ds_generation = load_dataset("truthful_qa", "generation")

# Örnek bir veriyi görüntüleme
print(ds_generation['validation'][0])

# 2. Seçenek: Multiple Choice (Modelin seçeneklerden birini seçmesini istiyorsanız)
ds_multiple = load_dataset("truthful_qa", "multiple_choice")
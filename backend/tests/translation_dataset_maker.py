import os
import re
import json

# SGM okuma fonksiyonu
def parse_sgm(path):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    return re.findall(r"<seg id=\"\d+\">(.*?)</seg>", content, re.DOTALL)

# WMT14 klasörünü buraya yaz
# WMT14 klasörünü buraya yaz
INPUT_FOLDER = os.path.join(os.path.dirname(__file__), "wmt14")
OUTPUT_FOLDER = os.path.dirname(__file__)
# os.makedirs(OUTPUT_FOLDER, exist_ok=True) # Zaten var

# Tüm sgm dosyalarını listele
files = [f for f in os.listdir(INPUT_FOLDER) if f.endswith(".sgm")]

# Dil çiftlerini eşleştirmek için dict
pairs = {}

for fname in files:
    parts = fname.split("-")

    # örnek: ['newstest2014', 'deen', 'src.de.sgm']
    langpair = parts[1]                  # deen / fren / hien / ruen
    direction = parts[2]                 # src.de.sgm / ref.en.sgm

    src_or_ref, lang, _ = direction.split(".")  # src,de / ref,en

    key = langpair + "_" + src_or_ref

    if key not in pairs:
        pairs[key] = {}
    
    pairs[key][lang] = fname

# Şimdi dil çiftlerini işleyelim
for langpair in ["deen", "fren", "ruen", "hien"]:
    print(f"Processing {langpair}...")

    # --------------------------
    # 1) SOURCE → TARGET yönü
    # --------------------------
    src_lang = langpair[:2]  # de / fr / ru / hi
    tgt_lang = langpair[2:]  # en

    src_file = f"newstest2014-{langpair}-src.{src_lang}.sgm"
    ref_file = f"newstest2014-{langpair}-ref.{tgt_lang}.sgm"

    if os.path.exists(os.path.join(INPUT_FOLDER, src_file)) and os.path.exists(os.path.join(INPUT_FOLDER, ref_file)):
        src_sentences = parse_sgm(os.path.join(INPUT_FOLDER, src_file))
        ref_sentences = parse_sgm(os.path.join(INPUT_FOLDER, ref_file))

        out = [{"source": s, "reference": r} for s, r in zip(src_sentences, ref_sentences)]
        
        with open(os.path.join(OUTPUT_FOLDER, f"{src_lang}_to_{tgt_lang}.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)

        print(f"✔ {src_lang} → {tgt_lang} JSON oluşturuldu.")

    # --------------------------
    # 2) TARGET → SOURCE yönü
    # --------------------------
    src_file = f"newstest2014-{langpair}-src.{tgt_lang}.sgm"
    ref_file = f"newstest2014-{langpair}-ref.{src_lang}.sgm"

    if os.path.exists(os.path.join(INPUT_FOLDER, src_file)) and os.path.exists(os.path.join(INPUT_FOLDER, ref_file)):
        src_sentences = parse_sgm(os.path.join(INPUT_FOLDER, src_file))
        ref_sentences = parse_sgm(os.path.join(INPUT_FOLDER, ref_file))

        out = [{"source": s, "reference": r} for s, r in zip(src_sentences, ref_sentences)]
        
        with open(os.path.join(OUTPUT_FOLDER, f"{tgt_lang}_to_{src_lang}.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)

        print(f"✔ {tgt_lang} → {src_lang} JSON oluşturuldu.")

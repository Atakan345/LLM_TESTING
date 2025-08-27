import re
from dataclasses import dataclass
from typing import Optional, Literal, Dict, Any

import textstat  # EN-Flesch için

Lang = Literal["tr", "en"]

# ----------------------------
# Yardımcı: basit normalizasyon
# ----------------------------
def _normalize(text: str) -> str:
    # HTML benzeri boşlukları sadeleştir, çoklu boşlukları tek boşluğa indir
    text = re.sub(r"\s+", " ", text.strip())
    return text

# ----------------------------
# Yardımcı: token ve sayaçlar
# ----------------------------
_SENT_SPLIT = re.compile(r"[.!?;:…]+(?:\s+|$)")
_WORD_RE = re.compile(r"[A-Za-zÇĞİIÖŞÜçğıiöşü0-9']+")

def _split_sentences(text: str) -> list[str]:
    # Sonunda noktalama yoksa da cümle sayılabilsin diye fallback
    parts = [p.strip() for p in _SENT_SPLIT.split(text) if p.strip()]
    return parts if parts else ([text] if text else [])

def _tokenize_words(text: str) -> list[str]:
    return _WORD_RE.findall(text)

# ----------------------------
# Türkçe hece sayacı (yaklaşık)
# ----------------------------
_TR_VOWELS = "aeıioöuüAEIİOÖUÜ"

def _count_syllables_tr(word: str) -> int:
    # Yaklaşık: ardışık sesli kümeleri 1 hece say
    # (Türkçe için pratikte gayet iş görür; özel durumlar çok az etkiler)
    syllables = 0
    in_vowel = False
    for ch in word:
        if ch in _TR_VOWELS:
            if not in_vowel:
                syllables += 1
                in_vowel = True
        else:
            in_vowel = False
    return max(syllables, 1)  # hecesiz görünen kısaltmalar vs. için en az 1

def _count_syllables_text_tr(words: list[str]) -> int: # tüm metindeki hecelerin toplamını döndürür.
    return sum(_count_syllables_tr(w) for w in words)

# ----------------------------
# Puan yorumlayıcılar
# ----------------------------
def _interpret_tr(atesman_score: float) -> str:
    # Kaynak: Ateşman (1997) – tipik eşikler; pratik aralıklar
    if atesman_score >= 90:
        return "Çok Kolay ✅ (İlkokul düzeyi, herkes rahatça anlayabilir)"
    elif atesman_score >= 70:
        return "Kolay 👍 (Ortaokul düzeyi, çoğu kişi rahat okur)"
    elif atesman_score >= 50:
        return "Orta 📖 (Lise düzeyi, biraz dikkat gerektirir)"
    elif atesman_score >= 30:
        return "Zor ⚠️ (Üniversite düzeyi, yoğun/akademik dil)"
    else:
        return "Çok Zor 🔬 (Teknik/akademik metin, uzmanlık gerektirir)"

def _interpret_en(flesch_score: float) -> str:
    if flesch_score >= 90:
        return "Very Easy ✅ (5th grade)"
    elif flesch_score >= 70:
        return "Easy 👍 (7th grade)"
    elif flesch_score >= 50:
        return "Fairly Difficult 📖 (10th–12th)"
    elif flesch_score >= 30:
        return "Difficult ⚠️ (College)"
    else:
        return "Very Confusing 🔬 (Academic/technical)"

# ----------------------------
# Veri yapısı: detaylı rapor
# ----------------------------
@dataclass
class ReadabilityReport:
    ok: bool
    message: str
    lang: Lang
    score_name: str
    score: Optional[float]
    level: Optional[str]
    sentences: int
    words: int
    syllables: Optional[int]
    avg_words_per_sentence: Optional[float]
    avg_syllables_per_word: Optional[float]
    raw: Dict[str, Any]

# ----------------------------
# Ateşman (TR) ve Flesch (EN)
# ----------------------------
def _atesman_tr(sentences: int, words: int, syllables: int) -> float:
    # Ateşman okunabilirlik: 198.825 − 40.175*(hece/kelime) − 2.610*(kelime/cümle)
    if sentences == 0 or words == 0:
        return 0.0
    return 198.825 - 40.175 * (syllables / words) - 2.610 * (words / sentences)

def readability_analyze(
    text: str,
    lang: Lang = "tr",
    min_words: int = 20,
    min_sentences: int = 1,
) -> ReadabilityReport:
    """
    Metni analiz eder ve dil’e göre uygun okunabilirlik skorunu hesaplar.
    - lang="tr": Ateşman
    - lang="en": Flesch Reading Ease (textstat)
    Kısa veya geçersiz metinlerde ok=False ve açıklayıcı mesaj döner.
    """
    try:
        if not isinstance(text, str):
            return ReadabilityReport(
                ok=False, message="Geçersiz giriş: metin değil.",
                lang=lang, score_name="Ateşman" if lang=="tr" else "Flesch",
                score=None, level=None, sentences=0, words=0, syllables=None,
                avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
            )

        text_n = _normalize(text)
        if not text_n:
            return ReadabilityReport(
                ok=False, message="Boş metin.",
                lang=lang, score_name="Ateşman" if lang=="tr" else "Flesch",
                score=None, level=None, sentences=0, words=0, syllables=None,
                avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
            )

        sentences_list = _split_sentences(text_n)
        words_list = _tokenize_words(text_n)

        s_count = len(sentences_list)
        w_count = len(words_list)

        if s_count < min_sentences or w_count < min_words:
            return ReadabilityReport(
                ok=False,
                message=f"Metin çok kısa (cümle={s_count}, kelime={w_count}). "
                        f"En az {min_sentences} cümle ve {min_words} kelime önerilir.",
                lang=lang, score_name="Ateşman" if lang=="tr" else "Flesch",
                score=None, level=None, sentences=s_count, words=w_count,
                syllables=None, avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
            )

        if lang == "tr":
            # Türkçe: heceleri kendimiz sayıyoruz
            syll = _count_syllables_text_tr(words_list)
            avg_wps = w_count / s_count
            avg_spw = syll / w_count
            score = _atesman_tr(s_count, w_count, syll)
            level = _interpret_tr(score)
            return ReadabilityReport(
                ok=True, message="Başarılı",
                lang=lang, score_name="Ateşman",
                score=round(score, 2), level=level,
                sentences=s_count, words=w_count, syllables=syll,
                avg_words_per_sentence=round(avg_wps, 3),
                avg_syllables_per_word=round(avg_spw, 3),
                raw={"formula": "198.825 - 40.175*(S/W) - 2.610*(W/S)"}
            )
        else:
            # İngilizce: textstat ile Flesch
            flesch = textstat.flesch_reading_ease(text_n)
            avg_wps = w_count / s_count
            # textstat'tan hece ortalamasını direkt almayacağız; istersen buraya da bir tahmin eklenebilir.
            level = _interpret_en(flesch)
            return ReadabilityReport(
                ok=True, message="Success",
                lang=lang, score_name="Flesch",
                score=round(float(flesch), 2), level=level,
                sentences=s_count, words=w_count, syllables=None,
                avg_words_per_sentence=round(avg_wps, 3),
                avg_syllables_per_word=None,
                raw={"library": "textstat.flesch_reading_ease"}
            )

    except Exception as e:
        return ReadabilityReport(
            ok=False, message=f"Hata: {e}",
            lang=lang, score_name="Ateşman" if lang=="tr" else "Flesch",
            score=None, level=None, sentences=0, words=0, syllables=None,
            avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
        )

# ----------------------------
# Kullanım örnekleri (CLI/Script)
# ----------------------------
if __name__ == "__main__":
    tr_text = """Yapay zeka günümüzde birçok alanda kullanılmaktadır.  
Öğrenciler ders çalışırken bile bu teknolojiden faydalanabiliyor.  
Ayrıca şirketler verimliliklerini artırmak için yapay zekayı tercih ediyor.  
Fakat bazı durumlarda etik sorunlar gündeme gelebiliyor.  
Bu nedenle yapay zekanın dikkatli bir şekilde geliştirilmesi önemlidir.  
"""
    en_text = """Artificial intelligence is used in many fields today.  
Students can benefit from this technology even while studying.  
Companies also prefer AI to increase their productivity.  
However, in some cases ethical issues may arise.  
Therefore, it is important to develop artificial intelligence carefully.  
"""

    print("=== Türkçe Metin ===")
    print(readability_analyze(tr_text, lang="tr"))
    print("\n=== İngilizce Metin ===")
    print(readability_analyze(en_text, lang="en"))



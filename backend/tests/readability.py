import re
from dataclasses import dataclass
from typing import Optional, Literal, Dict, Any

import textstat  # EN - Flesch için

Lang = Literal["en"]  # Yalnızca İngilizce

# ----------------------------
# Yardımcı: basit normalizasyon
# ----------------------------
def _normalize(text: str) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    return text

# ----------------------------
# Yardımcı: token ve sayaçlar
# ----------------------------
_SENT_SPLIT = re.compile(r"[.!?;:…]+(?:\s+|$)")
_WORD_RE = re.compile(r"[A-Za-zÇĞİIÖŞÜçğıiöşü0-9']+")

def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENT_SPLIT.split(text) if p.strip()]
    return parts if parts else ([text] if text else [])

def _tokenize_words(text: str) -> list[str]:
    return _WORD_RE.findall(text)

# ----------------------------
# Puan yorumlayıcı (EN)
# ----------------------------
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
    process: bool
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
# Analiz (Yalnızca EN / Flesch)
# ----------------------------
def readability_analyze(
    text: str,
    lang: Lang = "en",
    min_words: int = 20,
    min_sentences: int = 1,
) -> ReadabilityReport:
    """
    LLM'den dönen **İngilizce** response metnini analiz eder
    ve Flesch Reading Ease skorunu hesaplar.
    Not: Bu modül yalnızca EN (Flesch) destekler.
    """
    try:
        if not isinstance(text, str):
            return ReadabilityReport(
                process=False, message="Invalid input: not a string.",
                lang="en", score_name="Flesch",
                score=None, level=None, sentences=0, words=0, syllables=None,
                avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
            )

        text_n = _normalize(text)
        if not text_n:
            return ReadabilityReport(
                process=False, message="Empty text.",
                lang="en", score_name="Flesch",
                score=None, level=None, sentences=0, words=0, syllables=None,
                avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
            )

        sentences_list = _split_sentences(text_n)
        words_list = _tokenize_words(text_n)

        s_count = len(sentences_list)
        w_count = len(words_list)

        if s_count < min_sentences or w_count < min_words:
            return ReadabilityReport(
                process=False,
                message=f"Text too short (sentences={s_count}, words={w_count}). "
                        f"At least {min_sentences} sentence(s) and {min_words} word(s) recommended.",
                lang="en", score_name="Flesch",
                score=None, level=None, sentences=s_count, words=w_count,
                syllables=None, avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
            )

        # İngilizce: textstat ile Flesch
        flesch = textstat.flesch_reading_ease(text_n)
        avg_wps = w_count / s_count

        # Hece metriklerini de hesapla
        syll = int(textstat.syllable_count(text_n))              # toplam hece
        avg_spw = float(textstat.avg_syllables_per_word(text_n)) # kelime başına ort. hece

        level = _interpret_en(flesch)

        return ReadabilityReport(
            process=True, message="Success",
            lang="en", score_name="Flesch",
            score=round(float(flesch), 2), level=level,
            sentences=s_count, words=w_count,
            syllables=syll,
            avg_words_per_sentence=round(avg_wps, 3),
            avg_syllables_per_word=round(avg_spw, 3),
            raw={"library": "textstat.flesch_reading_ease"}
        )

    except Exception as e:
        return ReadabilityReport(
            process=False, message=f"Error: {e}",
            lang="en", score_name="Flesch",
            score=None, level=None, sentences=0, words=0, syllables=None,
            avg_words_per_sentence=None, avg_syllables_per_word=None, raw={}
        )

# ----------------------------
# Kullanım örneği (CLI/Script) — Yalnızca EN
# ----------------------------
if __name__ == "__main__":
    en_text = """Artificial intelligence is used in many fields today.
Students can benefit from this technology even while studying.
Companies also prefer AI to increase their productivity.
However, in some cases ethical issues may arise.
Therefore, it is very very  very important to develop artificial intelligence carefully.
"""
    print("=== English Text ===")
    print(readability_analyze(en_text, lang="en"))

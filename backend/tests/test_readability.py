"""
Okunabilirlik analizi yardımcıları (yalnızca EN, Flesch Reading Ease).

Bu modül; LLM'den dönen yanıt metnini alıp `textstat` kütüphanesi ile Flesch
Reading Ease hesaplayan tek bir halka açık fonksiyon (`readability_analyze`)
sağlar. Dönüş tipi; başarı bilgisini ve detaylı metrikleri içeren
`ReadabilityReport` dataclass'ıdır.

Temel özellikler
- Dil: Sadece İngilizce (Flesch skoru).
- Kısa metin koruması: Minimum kelime/cümle eşikleri ayarlanabilir; eşik
altındaysa `process=False` döner ve sayısal alanlar None olur.
"""

import re
from dataclasses import dataclass
from typing import Optional, Literal, Dict, Any, List

import textstat  # EN - Flesch için

from .common import wrap_result  # JSON wrap helper 
from .openrouter import generate_with_openrouter, OpenRouterError

Lang = Literal["en"]

# ----------------------------
# Yardımcı: basit normalizasyon & tokenize
# ----------------------------
_SENT_SPLIT = re.compile(r"[.!?;:…]+(?:\s+|$)")
_WORD_RE = re.compile(r"[A-Za-zÇĞİIÖŞÜçğıiöşü0-9']+")

def _normalize(text: str) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    return text

def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENT_SPLIT.split(text) if p.strip()]
    return parts if parts else ([text] if text else [])

def _tokenize_words(text: str) -> list[str]:
    return _WORD_RE.findall(text)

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
# Readability raporu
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
# Analiz
# ----------------------------
def readability_analyze(
    text: str,   # LLM answer 
    lang: Lang = "en",
    min_words: int = 20,
    min_sentences: int = 1,
) -> ReadabilityReport:
    try:
        if not isinstance(text, str) or not text.strip():
            return ReadabilityReport(
                process=False, message="Invalid or empty text",
                lang="en", score_name="Flesch",
                score=None, level=None,
                sentences=0, words=0, syllables=None,
                avg_words_per_sentence=None, avg_syllables_per_word=None,
                raw={}
            )

        text_n = _normalize(text)
        sentences_list = _split_sentences(text_n)
        words_list = _tokenize_words(text_n)
        s_count = len(sentences_list)
        w_count = len(words_list)

        if s_count < min_sentences or w_count < min_words:
            return ReadabilityReport(
                process=False,
                message=f"Text too short (sentences={s_count}, words={w_count}).",
                lang="en", score_name="Flesch",
                score=None, level=None,
                sentences=s_count, words=w_count,
                syllables=None, avg_words_per_sentence=None, avg_syllables_per_word=None,
                raw={}
            )

        flesch = textstat.flesch_reading_ease(text_n)
        syll = int(textstat.syllable_count(text_n))
        avg_wps = w_count / s_count
        avg_spw = float(textstat.avg_syllables_per_word(text_n))
        level = _interpret_en(flesch)

        return ReadabilityReport(
            process=True, message="Success",
            lang="en", score_name="Flesch",
            score=round(flesch, 2), level=level,
            sentences=s_count, words=w_count,
            syllables=syll,
            avg_words_per_sentence=round(avg_wps, 3),
            avg_syllables_per_word=round(avg_spw, 3),
            raw={
                "library": "textstat.flesch_reading_ease",
                "calculation": {
                    "formula_parts": {
                        "constant": 206.835,
                        "sentence_penalty": round(1.015 * avg_wps, 3),
                        "syllable_penalty": round(84.6 * avg_spw, 3)
                    },
                    "final_calculation": f"206.835 - {round(1.015 * avg_wps, 3)} - {round(84.6 * avg_spw, 3)} = {round(flesch, 2)}"
                }
            }
        )

    except Exception as e:
        return ReadabilityReport(
            process=False, message=f"Error: {e}",
            lang="en", score_name="Flesch",
            score=None, level=None,
            sentences=0, words=0, syllables=None,
            avg_words_per_sentence=None, avg_syllables_per_word=None,
            raw={}
        )

# ----------------------------
# Backend entry point
# ----------------------------
def run_test(prompt: str, api_key: str, model: str, url: str) -> dict:
    """
    Frontend prompt -> LLM (frontend model & API key) -> readability analysis -> JSON output
    """
    try:
        # LLM'den yanıt al
        answer = generate_with_openrouter(model=model, prompt=prompt, api_key=api_key, url=url)

        # LLM yanıtını analiz et
        report = readability_analyze(answer)

        details = {
            "answer": answer,  
            "lang": report.lang,
            "score_name": report.score_name,
            "level": report.level,            
            "methodology": "Flesch Reading Ease Score",
            "formula": "206.835 - 1.015 × (total words / total sentences) - 84.6 × (total syllables / total words)",            
            "sentences": report.sentences,
            "words": report.words,
            "syllables": report.syllables,
            "avg_words_per_sentence": report.avg_words_per_sentence,
            "avg_syllables_per_word": report.avg_syllables_per_word,           
            "library_used": "textstat",
        }

        return wrap_result(
            test_name="readability",
            score=report.score if report.score is not None else 0.0,
            process=report.process,
            message=report.message,
            details=details,
            model=model
        )

    except Exception as e:
        return wrap_result(
            test_name="readability",
            score=0.0,
            process=False,
            message=f"Exception: {e}",
            details={},
            model=model
        )

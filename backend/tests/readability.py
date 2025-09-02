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

import os
import re
import requests
from dataclasses import dataclass
from typing import Optional, Literal, Dict, Any, List

from .common import wrap_result  # en üste ekle

import textstat  # EN - Flesch için

Lang = Literal["en"]  # Yalnızca İngilizce

# --------------------------------------------------
# LLM üretim yardımcıları (OpenRouter varsayılanıyla)
# --------------------------------------------------

# Kullanıcıya sunacağın modellerin listesi
ALLOWED_MODELS: List[str] = [
    "google/gemini-2.5-flash-image-preview:free",
    "cognitivecomputations/dolphin-mistral-24b-venice-edition:free",
    "google/gemma-3n-e2b-it:free",
    "mistralai/mistral-small-3.2-24b-instruct:free",
    "deepseek/deepseek-r1-0528-qwen3-8b:free",
    "mistralai/devstral-small-2505:free",
    "qwen/qwen3-4b:free",
    "meta-llama/llama-3.3-8b-instruct:free",
    "qwen/qwen3-30b-a3b:free",
    "qwen/qwen3-14b:free",
    "mistralai/mistral-small-3.1-24b-instruct:free",
    "google/gemma-3-27b-it:free",
    "qwen/qwen2.5-vl-72b-instruct:free",
    "mistralai/mistral-7b-instruct:free",
]

OPENROUTER_API_KEY_ENV = "OPENROUTER_API_KEY"
DEFAULT_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class LLMProviderError(RuntimeError):
    """LLM sağlayıcı konfigürasyonu ya da HTTP/ayrıştırma hataları."""
    pass


def generate_with_llm(
    model: str,
    prompt: str,
    *,
    temperature: float = 0.2,
    max_tokens: int = 512,
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
) -> str:
    """Tek model için LLM çağrısı yap ve metni döndür.

    Kurallar
    - Model `ALLOWED_MODELS` içindeyse: `api_url`/`api_key` verilmemişse
      varsayılan OpenRouter kullanılır (env: OPENROUTER_API_KEY).
    - Model listede değilse: `api_url` ve `api_key` zorunludur ve UI'den gelmelidir.
    """
    use_default = (model in ALLOWED_MODELS) and (not api_url) and (not api_key)

    if use_default:
        api_url = DEFAULT_OPENROUTER_URL
        api_key = os.getenv(OPENROUTER_API_KEY_ENV)
        if not api_key:
            raise LLMProviderError(f"{OPENROUTER_API_KEY_ENV} environment variable is not set")
    else:
        if not api_url or not api_key:
            raise LLMProviderError("Custom provider requires both api_url and api_key")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        # İsteğe bağlı
        "HTTP-Referer": "http://localhost",
        "X-Title": "Readability Service",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    r = requests.post(api_url, headers=headers, json=payload, timeout=60)
    if r.status_code != 200:
        raise LLMProviderError(f"LLM HTTP {r.status_code}: {r.text}")

    data = r.json()
    try:
        text = data["choices"][0]["message"]["content"]
    except Exception:
        raise LLMProviderError(f"Unexpected LLM response format: {data}")

    return (text or "").strip()


def generate_multi(
    models: List[str],
    prompt: str,
    *,
    temperature: float = 0.2,
    max_tokens: int = 512,
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Birden fazla model için sırayla üretim yap.

    Eğer `models` içinde ALLOWED_MODELS dışında bir model varsa ve `api_url`/`api_key`
    verilmemişse hata fırlatır.
    """
    if any(m not in ALLOWED_MODELS for m in models) and (not api_url or not api_key):
        raise LLMProviderError("Custom models require api_url and api_key in the request payload")

    results: List[Dict[str, Any]] = []
    for m in models:
        answer = generate_with_llm(
            m,
            prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            api_url=api_url,
            api_key=api_key,
        )
        results.append({"model": m, "answer": answer})
    return results


# ----------------------------
# Yardımcı: basit normalizasyon
# ----------------------------
def _normalize(text: str) -> str:
    """Girdideki boşlukları normalize et.

    - Birden fazla boşluğu tek boşluğa düşürür
    - Baştaki/sondaki boşlukları kırpar
    """
    text = re.sub(r"\s+", " ", text.strip())
    return text

# ----------------------------
# Yardımcı: token ve sayaçlar
# ----------------------------
_SENT_SPLIT = re.compile(r"[.!?;:…]+(?:\s+|$)")
_WORD_RE = re.compile(r"[A-Za-zÇĞİIÖŞÜçğıiöşü0-9']+")

def _split_sentences(text: str) -> list[str]:
    """Noktalama işaretlerine göre basit cümle bölme.

    Girdi boş değilse boş olmayan bir liste döner; aksi halde boş liste döner.
    """
    parts = [p.strip() for p in _SENT_SPLIT.split(text) if p.strip()]
    return parts if parts else ([text] if text else [])

def _tokenize_words(text: str) -> list[str]:
    """Sayım için kelimeleri (harf, rakam, kesme işareti) ayrıştır."""
    return _WORD_RE.findall(text)

# ----------------------------
# Puan yorumlayıcı (EN)
# ----------------------------
def _interpret_en(flesch_score: float) -> str:
    """Flesch skorunu okunabilir zorluk etiketine dönüştür."""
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
    """Yapılandırılmış okunabilirlik sonucu.

    Alanlar
    - process: Analiz başarılı ve eşikler sağlandıysa True; aksi halde False.
    - message: Durum veya hata metni (örn. kısa metin nedeni).
    - lang: Dil etiketi ("en").
    - score_name: Metrik adı ("Flesch").
    - score: Flesch skoru (float) ya da uygulanamıyorsa None.
    - level: İnsan tarafından okunabilir zorluk etiketi ya da None.
    - sentences: Tespit edilen cümle sayısı.
    - words: Tespit edilen kelime sayısı.
    - syllables: Toplam hece sayısı (int) ya da hesaplanmadıysa None.
    - avg_words_per_sentence: Cümle başına ortalama kelime sayısı (float) ya da None.
    - avg_syllables_per_word: Kelime başına ortalama hece (float) ya da None.
    - raw: Düşük seviye meta bilgi (örn. kullanılan kütüphane).
    """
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
    """Verilen metin için İngilizce Flesch Reading Ease hesapla.

    Parametreler
    - text: Değerlendirilecek yanıt metni.
    - lang: Dil etiketi (şu an yalnızca "en" desteklenir).
    - min_words: Minimum kelime eşiği; sağlanmazsa kısa-metin raporu döner.
    - min_sentences: Minimum cümle eşiği; sağlanmazsa kısa-metin raporu döner.

    Dönüş
    - Başarı bayrağı, skor, seviye, sayaçlar ve ortalamaları içeren
      ReadabilityReport. Eşikler karşılanmazsa veya hata olursa sayısal alanlar
      None olur ve `process=False` uygun bir açıklama içerir.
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
        avg_wps = w_count / s_count # cümle başına ortalama kelime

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
    
def run_test(prompt: str, api_key: str, model: str) -> dict:
    """
    Backend tarafından çağrılan zorunlu giriş noktası.
    
    Parametreler:
    - prompt: Kullanıcıdan gelen metin (LLM yanıtı)
    - api_key, model: Şu an kullanılmıyor, interface gereği mevcut
    
    Dönüş:
    - Backend’in beklediği JSON şeması: test, score, process, message, details
    """
    try:
        report = readability_analyze(prompt)

        details = {
            "lang": report.lang,
            "score_name": report.score_name,
            "level": report.level,
            "sentences": report.sentences,
            "words": report.words,
            "syllables": report.syllables,
            "avg_words_per_sentence": report.avg_words_per_sentence,
            "avg_syllables_per_word": report.avg_syllables_per_word,
            "raw": report.raw,
        }

        return wrap_result(
            test_name="readability",
            score=report.score if report.score is not None else 0.0,
            process=report.process,
            message=report.message,
            details=details
        )
    except Exception as e:
        return wrap_result(
            test_name="readability",
            score=0.0,
            process=False,
            message=f"Exception: {e}",
            details={}
        )

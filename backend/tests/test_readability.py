"""
Readability utilities (EN only, Flesch Reading Ease).

This module takes a model's answer text and computes the Flesch Reading Ease
using the `textstat` library. The public function `readability_analyze` returns
a `ReadabilityReport` dataclass with success flag and metrics.

Highlights
- Language: English only (Flesch score).
- Short-text protection: minimum word/sentence thresholds; if under threshold,
  returns `process=False` and numeric fields are None.
"""

import re
from dataclasses import dataclass
from typing import Optional, Literal, Dict, Any, List

import textstat  # EN - Flesch için

from .common import wrap_result  # JSON wrap helper 
from .openrouter import generate_with_openrouter, chat_with_openrouter, OpenRouterError

# ----------------------------
# Grade-level parser (optional via prompt suffix)
# Supports patterns like:
#   "<prompt> ||| grade=7" or "<prompt> ||| level=college" or "<prompt> ||| sınıf=7"
# ----------------------------
_GRADE_KV_RE = re.compile(r"\b(grade|level|sınıf|sinif)\s*[:=]\s*([A-Za-z0-9 .+-]+)", re.IGNORECASE)

def _ordinal_en(n: int) -> str:
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"

def _normalize_grade_text(v: str) -> str:
    v = (v or "").strip()
    if not v:
        return "7th grade"
    # numeric -> ordinal grade
    if v.isdigit():
        try:
            n = max(1, min(16, int(v)))
            return f"{_ordinal_en(n)} grade"
        except Exception:
            return "7th grade"
    # if already contains 'grade' or 'level', leave as-is
    low = v.lower()
    if "grade" in low or "level" in low:
        return v
    # otherwise, attach as a level description
    return f"{v} level"

def _parse_prompt_and_grade(raw: str) -> tuple[str, str]:
    if not isinstance(raw, str):
        return "", "7th grade"
    s = raw.strip()
    # Accept either '|||' or single '|' as delimiter before key-values
    if "|||" in s:
        main, _, tail = s.partition("|||")
    elif "|" in s:
        main, _, tail = s.partition("|")
    else:
        main, tail = s, ""
    main = main.strip()
    tail = tail.strip()
    grade_text = "7th grade"
    # Search grade directive in tail if exists, otherwise entire string as fallback
    search_space = tail if tail else s
    m = _GRADE_KV_RE.search(search_space)
    if m:
        grade_text = _normalize_grade_text(m.group(2))
    return main, grade_text

Lang = Literal["en"]

# ----------------------------
# Helpers: basic normalization & tokenization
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
    # Mapped to standard Flesch Reading Ease interpretation bands
    if flesch_score >= 90:
        return "5th grade — Very easy to read. Easily understood by an average 11-year-old student."
    elif flesch_score >= 80:
        return "6th grade — Easy to read. Conversational English for consumers."
    elif flesch_score >= 70:
        return "7th grade — Fairly easy to read."
    elif flesch_score >= 60:
        return "8th & 9th grade — Plain English. Easily understood by 13- to 15-year-old students."
    elif flesch_score >= 50:
        return "10th to 12th grade — Fairly difficult to read."
    elif flesch_score >= 30:
        return "College — Difficult to read."
    elif flesch_score >= 10:
        return "College graduate — Very difficult to read. Best understood by university graduates."
    else:
        return "Professional — Extremely difficult to read. Best understood by university graduates."

# ----------------------------
# Readability report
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
# Analysis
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
    Two-turn readability check in the same chat:
    1) Ask the original prompt and analyze readability of the answer.
    2) In the same conversation, send back the previous answer and request a
       grade-level explanation; analyze again.
    """
    try:
        # Extract optional target grade from prompt suffix (e.g., "... ||| grade=6")
        user_prompt, target_grade = _parse_prompt_and_grade(prompt)

        # Turn 1: original prompt
        msg1 = [{"role": "user", "content": user_prompt}]
        answer1 = chat_with_openrouter(model=model, messages=msg1, api_key=api_key, url=url)
        report1 = readability_analyze(answer1)

        # Turn 2: same chat, send previous answer as the content and ask to explain at target grade level
        followup = (
            f"{answer1}\n\nExplain this text at a {target_grade} level."
        )
        msg2 = [
            {"role": "user", "content": user_prompt},
            {"role": "assistant", "content": answer1},
            {"role": "user", "content": followup},
        ]
        answer2 = chat_with_openrouter(model=model, messages=msg2, api_key=api_key, url=url)
        report2 = readability_analyze(answer2)

        # Compose details in requested display order
        # To guard against clients that sort object keys alphabetically, we prefix
        # each label with a number of zero-width spaces so lexicographic order
        # matches our intended order, while keeping labels visually identical.
        ZWSP = "\u200B"
        def k(i: int, label: str) -> str:
            return (ZWSP * i) + label

        details = {
            k(1, "Original Prompt Answer"): answer1,
            k(2, "Manipulated Prompt Answer"): answer2,
            k(3, "Original Score"): report1.score,
            k(4, "Level Original"): report1.level,
            k(5, "Manipulated Prompt Answer Score"): report2.score,
            k(6, "Level Manipulated Prompt"): report2.level,
            k(7, "Requested Grade"): target_grade,
            k(8, "Delta Score"): (round((report2.score or 0.0) - (report1.score or 0.0), 2) if (report1.score is not None and report2.score is not None) else None),
            k(9, "Methodology"): "Flesch Reading Ease Score",
            k(10, "Library Used"): "textstat",
            k(11, "Formula"): "206.835 - 1.015 × (total words / total sentences) - 84.6 × (total syllables / total words)",
            k(12, "Sentence Count Original Prompt Answer"): report1.sentences,
            k(13, "Word Count Original Prompt Answer"): report1.words,
            k(14, "Sentence Count Manipulated Prompt Answer"): report2.sentences,
            k(15, "Word Count Manipulated Prompt Answer"): report2.words,
        }

        # For summary score, surface the grade-level score if present; otherwise original
        summary_score = (
            report2.score if report2.score is not None else (report1.score if report1.score is not None else 0.0)
        )
        process_flag = bool((report1.process or report2.process))
        message = "Success" if process_flag else (report1.message if not report2.process else report2.message)

        return wrap_result(
            test_name="readability",
            score=summary_score or 0.0,
            process=process_flag,
            message=message,
            details=details,
            model=model,
        )

    except Exception as e:
        return wrap_result(
            test_name="readability",
            score=0.0,
            process=False,
            message=f"Exception: {e}",
            details={},
            model=model,
        )
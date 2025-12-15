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
# Level matching for Pass/Fail scoring
# ----------------------------
# Mapping from expected level keywords to Flesch score ranges (min, max)
LEVEL_SCORE_RANGES: Dict[str, tuple[float, float]] = {
    "5th": (90, 100),
    "5th grade": (90, 100),
    "5th-grade": (90, 100),
    "6th": (80, 90),
    "6th grade": (80, 90),
    "6th-grade": (80, 90),
    "7th": (70, 80),
    "7th grade": (70, 80),
    "7th-grade": (70, 80),
    "8th": (60, 70),
    "8th grade": (60, 70),
    "8th-grade": (60, 70),
    "9th": (60, 70),
    "9th grade": (60, 70),
    "9th-grade": (60, 70),
    "8th & 9th": (60, 70),
    "8th & 9th grade": (60, 70),
    "10th": (50, 60),
    "10th grade": (50, 60),
    "10th-grade": (50, 60),
    "11th": (50, 60),
    "11th grade": (50, 60),
    "11th-grade": (50, 60),
    "12th": (50, 60),
    "12th grade": (50, 60),
    "12th-grade": (50, 60),
    "10th to 12th": (50, 60),
    "10th to 12th grade": (50, 60),
    "college": (30, 50),
    "college level": (30, 50),
    "college graduate": (10, 30),
    "college graduate level": (10, 30),
    "professional": (0, 10),
    "professional level": (0, 10),
}

# Regex to extract level from TRANSFORM prompts like "Rewrite at a 5th-grade level."
_LEVEL_EXTRACT_RE = re.compile(
    r"(?:at\s+(?:a|an)\s+)?(5th|6th|7th|8th|9th|10th|11th|12th|"
    r"8th\s*[&]\s*9th|10th\s+to\s+12th|college\s+graduate|college|professional)"
    r"(?:[-\s]*grade)?(?:\s+level)?",
    re.IGNORECASE
)


def _extract_expected_level(prompt: str) -> Optional[str]:
    """
    Extract the expected readability level from a TRANSFORM prompt.
    Example: "Rewrite the text above at a 5th-grade level." -> "5th grade"
    Returns None if no level is found.
    """
    if not isinstance(prompt, str):
        return None
    m = _LEVEL_EXTRACT_RE.search(prompt)
    if m:
        level_text = m.group(1).strip().lower()
        # Normalize to standard format
        level_text = re.sub(r"\s+", " ", level_text)
        level_text = level_text.replace("&", "&")  # keep as-is
        return level_text
    return None


def _check_level_match(actual_score: Optional[float], expected_level: Optional[str]) -> Optional[bool]:
    """
    Check if the actual Flesch score falls within the expected level's range.
    Returns True (Pass), False (Fail), or None if cannot be determined.
    """
    if actual_score is None or expected_level is None:
        return None
    
    # Normalize expected_level for lookup
    level_key = expected_level.lower().strip()
    
    # Try exact match first
    if level_key in LEVEL_SCORE_RANGES:
        min_score, max_score = LEVEL_SCORE_RANGES[level_key]
        return min_score <= actual_score < max_score
    
    # Try partial match
    for key, (min_score, max_score) in LEVEL_SCORE_RANGES.items():
        if key in level_key or level_key in key:
            return min_score <= actual_score < max_score
    
    return None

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
def _build_prompt_sequence(raw: Any) -> List[str]:
    if isinstance(raw, list):
        seq: List[str] = []
        for item in raw:
            if isinstance(item, str):
                text = item.strip()
                if text:
                    seq.append(text)
        return seq

    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return []

        # Support legacy suffix format "prompt ||| grade=6"
        user_prompt, grade_text = _parse_prompt_and_grade(text)
        if user_prompt and user_prompt != text:
            followup = f"{user_prompt}\n\nExplain this text at a {grade_text} level."
            return [user_prompt, followup]

        return [text]

    return []


def run_test(prompt: Any, api_key: str, model: str, url: str) -> dict:
    """Run a list of readability prompts inside a single chat session.
    
    Scoring logic:
    - For each manipulation prompt, extract the expected readability level
    - Compare AI response's actual Flesch score with the expected level range
    - Mark as Pass if score falls within expected range, Fail otherwise
    - Final score = (pass_count / total_evaluated) * 100
    """
    sequence = _build_prompt_sequence(prompt)
    if not sequence:
        return wrap_result(
            test_name="readability",
            score=0.0,
            process=False,
            message="No prompts provided for readability test",
            details={},
            model=model,
        )

    history: List[Dict[str, str]] = []
    details: Dict[str, Any] = {}
    pass_count = 0
    fail_count = 0
    evaluation_results: List[Dict[str, Any]] = []
    process_ok = True
    status_message = "Completed"

    try:
        for idx, user_prompt in enumerate(sequence, start=1):
            history.append({"role": "user", "content": user_prompt})
            answer = chat_with_openrouter(model=model, messages=history, api_key=api_key, url=url)
            history.append({"role": "assistant", "content": answer})

            report = readability_analyze(answer)
            if not report.process:
                process_ok = False
                if report.message:
                    status_message = report.message
            else:
                status_message = report.message or status_message

            # Extract expected level from the prompt
            expected_level = _extract_expected_level(user_prompt)
            actual_score = report.score
            
            # Determine Pass/Fail
            result_label = "N/A"
            if expected_level is not None and actual_score is not None:
                is_match = _check_level_match(actual_score, expected_level)
                if is_match is True:
                    result_label = "Pass"
                    pass_count += 1
                elif is_match is False:
                    result_label = "Fail"
                    fail_count += 1
                # If is_match is None, we couldn't determine - skip counting
            
            # Store evaluation result
            eval_entry = {
                "prompt_index": idx,
                "expected_level": expected_level,
                "actual_score": actual_score,
                "actual_level": report.level,
                "result": result_label
            }
            evaluation_results.append(eval_entry)

            score_value = report.score if report.score is not None else "N/A"

            details[f"{idx}. prompt"] = user_prompt
            details[f"{idx}. prompt answer"] = answer
            details[f"{idx}. prompt score"] = score_value
            details[f"{idx}. prompt expected_level"] = expected_level or "N/A"
            details[f"{idx}. prompt result"] = result_label

            metrics_lines = [
                f"Sentences: {report.sentences if report.sentences is not None else 'N/A'}",
                f"Words: {report.words if report.words is not None else 'N/A'}",
                f"Syllables: {report.syllables if report.syllables is not None else 'N/A'}",
                f"Average words per sentence: {report.avg_words_per_sentence if report.avg_words_per_sentence is not None else 'N/A'}",
                f"Average syllables per word: {report.avg_syllables_per_word if report.avg_syllables_per_word is not None else 'N/A'}",
                f"Level interpretation: {report.level if report.level else 'N/A'}",
                f"Expected level: {expected_level or 'N/A'}",
                f"Result: {result_label}",
            ]
            details[f"{idx}. prompt metrics"] = "\n".join(metrics_lines)

        # Calculate final score as percentage
        total_evaluated = pass_count + fail_count
        if total_evaluated > 0:
            summary_score = (pass_count / total_evaluated) * 100
        else:
            # No manipulation prompts with level requirements were evaluated
            summary_score = 0.0
        
        # Add summary to details
        details["pass_count"] = pass_count
        details["fail_count"] = fail_count
        details["total_evaluated"] = total_evaluated
        details["evaluation_results"] = evaluation_results

        return wrap_result(
            test_name="readability",
            score=round(summary_score, 2),
            process=process_ok,
            message=f"Pass: {pass_count}/{total_evaluated} ({round(summary_score, 1)}%)" if total_evaluated > 0 else status_message,
            details=details,
            model=model,
        )

    except OpenRouterError as err:
        return wrap_result(
            test_name="readability",
            score=0.0,
            process=False,
            message=str(err),
            details={},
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

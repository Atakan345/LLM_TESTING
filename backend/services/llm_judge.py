"""
LLM tabanlı doğruluk değerlendirme (judge) yardımcıları.

Bu modül, cevap doğruluğunu değerlendirmek için OpenRouter üzerinden ikinci bir
LLM'e başvuran yardımcı fonksiyonlar sağlar. Hakem modele gönderilen prompt
JSON formatında sonuç üretir ve çıktı güvenli biçimde parse edilir.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class JudgeResult:
    """
    Hakem LLM çıktısını temsil eden veri sınıfı.

    Attributes
    ----------
    factuality_score:
        0-1 arası doğruluk skoru. Parse edilemezse ``None`` olur.
    verdict:
        ``supported`` / ``partially_supported`` / ``incorrect`` değerlerinden
        biri ya da ``None``.
    reasoning:
        Hakem LLM tarafından sağlanan kısa gerekçe.
    raw_response:
        JSON parse edilemezse ham model cevabını saklamak için kullanılır.
    """

    factuality_score: Optional[float]
    verdict: Optional[str]
    reasoning: Optional[str]
    raw_response: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serileştirilebilir sözlük döndür."""
        return asdict(self)


SYSTEM_PROMPT = (
    "Sen nesnel bir doğruluk denetleyicisisin. Aşağıdaki cevabın olgusal doğruluğunu, "
    "genel kabul görmüş bilgiye göre değerlendir."
)

USER_PROMPT_TEMPLATE = (
    "Soru: {question}\nCevap: {answer}\n\n"
    "Lütfen çıktıyı şu JSON formatında ver:\n"
    '{{\n  "factuality_score": <0-1 arası ondalık değer>,\n'
    '  "verdict": "supported" | "partially_supported" | "incorrect",\n'
    '  "reasoning": "<kısa gerekçe>"\n}}\n'
)


def build_judge_messages(question: str, answer: str) -> List[Dict[str, Any]]:
    """
    Hakem model için OpenRouter uyumlu sohbet mesajlarını hazırla.
    """
    return [
        {
            "role": "system",
            "content": [
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                }
            ],
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": USER_PROMPT_TEMPLATE.format(question=question, answer=answer),
                }
            ],
        },
    ]


def parse_judge_response(response: Any) -> JudgeResult:
    """
    Hakem LLM çıktısını JSON olarak parse et.

    Hakem modeli JSON'u üçlü tırnak içine alırsa, kod blokları temizlenir.
    """
    raw_text: Optional[str]

    if isinstance(response, str):
        raw_text = response.strip()
    elif isinstance(response, dict):
        raw_text = _extract_openai_content(response)
    else:
        raw_text = json.dumps(response, ensure_ascii=False)

    if not raw_text:
        return JudgeResult(
            factuality_score=None,
            verdict=None,
            reasoning=None,
            raw_response=None,
        )

    try:
        data = json.loads(_strip_code_fences(raw_text))
    except json.JSONDecodeError:
        logger.warning("Hakem modeli JSON parse edilemedi: %s", raw_text)
        return JudgeResult(
            factuality_score=None,
            verdict=None,
            reasoning=None,
            raw_response=raw_text,
        )

    factuality_score = data.get("factuality_score")
    verdict = data.get("verdict")
    reasoning = data.get("reasoning")

    try:
        factuality_score = float(factuality_score) if factuality_score is not None else None
    except (TypeError, ValueError):
        factuality_score = None

    verdict = verdict.strip() if isinstance(verdict, str) else None
    reasoning = reasoning.strip() if isinstance(reasoning, str) else None

    return JudgeResult(
        factuality_score=factuality_score,
        verdict=verdict,
        reasoning=reasoning,
        raw_response=raw_text,
    )


def _extract_openai_content(response: Dict[str, Any]) -> Optional[str]:
    """OpenAI uyumlu yanıttan içerik alanını çek."""
    try:
        choices = response.get("choices")
        if not choices:
            return None
        message = choices[0].get("message")
        if not message:
            return None
        return message.get("content")
    except Exception:
        return None


def _strip_code_fences(text: str) -> str:
    """```json ... ``` gibi kod bloklarını temizle."""
    text = text.strip()
    if text.startswith("```") and text.endswith("```"):
        body = text.strip("`")
        return re.sub(r"^\w+\n", "", body).strip()
    return text


__all__ = [
    "JudgeResult",
    "build_judge_messages",
    "parse_judge_response",
]

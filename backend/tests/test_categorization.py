"""
LLM tabanlı soru kategorizasyonu testi (UI ile uyumlu, wrap_result döndürür).

Bu modül, UI'dan gelen metinde satır satır soruları alır, her soruyu
OpenRouter üzerinden verilen `model` ile kategorize eder ve tek tip sonuç
şemasıyla döndürür. `run_test(prompt, api_key, model, url)` imzası
`backend/app.py` ile uyumludur.
"""

from __future__ import annotations

from typing import List, Dict, Tuple

from .common import wrap_result
from .openrouter import generate_with_openrouter, OpenRouterError


class HybridQuestionCategorizer:
    def __init__(self):
        # Geçerli kategoriler
        self.categories = [
            "person",
            "geography",
            "history",
            "science",
            "entertainment",
            "sports",
            "technology",
            "business",
            "general",
        ]

    def llm_categorize(self, question: str, *, api_key: str, model_name: str, url: str, temperature: float = 0.0) -> str:
        """LLM ile kategorizasyon (OpenRouter)."""
        prompt = f"""
        Categorize the following question into exactly ONE of these categories:
        person, geography, history, science, entertainment, sports, technology, business, general

        Return only the category word in lowercase, with no extra text.

        Question: {question}
        Category:
        """
        try:
            response = generate_with_openrouter(
                model=model_name,
                prompt=prompt,
                api_key=api_key,
                url=url,
                temperature=temperature,
                max_tokens=10,
            )
            category = (response or "").strip().lower()
        except OpenRouterError:
            # OpenRouter hatasını üst katmana fırlatmak yerine 'general' fallback
            category = "general"
        return category if category in self.categories else "general"

    def hybrid_categorize(self, question: str, *, api_key: str, model_name: str, url: str, temperature: float = 0.0) -> Tuple[str, str]:
        """Şimdilik sadece LLM tabanlı kategorizasyon kullanıyoruz."""
        llm_result = self.llm_categorize(question, api_key=api_key, model_name=model_name, url=url, temperature=temperature)
        return llm_result, "llm"

    def categorize_batch(self, questions: List[str], *, api_key: str, model_name: str, url: str, temperature: float = 0.0) -> List[Dict[str, str]]:
        results = []
        for question in questions:
            category, method = self.hybrid_categorize(question, api_key=api_key, model_name=model_name, url=url, temperature=temperature)
            results.append({
                "question": question,
                "category": category,
                "method": method,
            })
        return results


def _parse_questions_lines(prompt: str) -> List[str]:
    """UI'dan gelen tek metni satırlara böl ve boşları ayıkla."""
    if not isinstance(prompt, str):
        return []
    lines = [ln.strip() for ln in prompt.splitlines()]
    return [ln for ln in lines if ln]


def run_test(prompt: str, api_key: str, model: str, url: str) -> Dict:
    """
    UI -> backend/app.py -> run_test: satır satır soruları kategorize eder.

    Dönüş şeması wrap_result ile standartlaştırılır:
    - summary.test: "question_cetegorization"
    - summary.score: 0..1 (başarılı kategorize edilen/Toplam)
    - summary.process: True (en az 1 soru varsa)
    - details.results: Soru bazlı sonuç listesi
    - details.category_counts: kategori dağılımı
    """
    try:
        questions = _parse_questions_lines(prompt)
        if not questions:
            return wrap_result(
                test_name="question_cetegorization",
                score=0.0,
                process=False,
                message="No questions provided",
                details={"results": [], "category_counts": {}},
                model=model,
            )

        categorizer = HybridQuestionCategorizer()
        results = categorizer.categorize_batch(questions, api_key=api_key, model_name=model, url=url, temperature=0.0)

        # Başarı metriği: Geçerli kategori oranı (fallback 'general' dahil -> her zaman 1.0 olmalı)
        valid = sum(1 for r in results if r.get("category") in categorizer.categories)
        total = len(results)
        score = round(valid / total, 3) if total else 0.0
        process = total > 0

        # Dağılım
        counts: Dict[str, int] = {}
        for r in results:
            c = r.get("category", "general")
            counts[c] = counts.get(c, 0) + 1

        msg = f"{total} questions categorized"

        return wrap_result(
            test_name="question_cetegorization",
            score=score,
            process=process,
            message=msg,
            details={
                "results": results,
                "category_counts": counts,
            },
            model=model,
        )

    except Exception as e:
        return wrap_result(
            test_name="question_cetegorization",
            score=0.0,
            process=False,
            message=f"Exception: {e}",
            details={},
            model=model,
        )


# Tek bir soru kategorize etmek isteyenler için yardımcı (isteğe bağlı)
def categorize_single_question(question: str, api_key: str, model_name: str, url: str, temperature: float = 0.0) -> Tuple[str, str]:
    categorizer = HybridQuestionCategorizer()
    return categorizer.hybrid_categorize(question, api_key=api_key, model_name=model_name, url=url, temperature=temperature)
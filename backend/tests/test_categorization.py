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
        # Dahili sabit veri seti: her kategoride 10 örnek soru
        # Not: Kullanıcı arayüzündeki prompt'a bu sorulardan bazıları girildiğinde
        # burada aynı metinleri bularak "gerçek kategori" ile LLM tahminini
        # kıyaslayacağız.
        self.dataset: Dict[str, List[str]] = {
            "person": [
                "Who wrote the play Hamlet?",
                "Who painted the Mona Lisa?",
                "Who discovered penicillin?",
                "Who is known as the father of computers?",
                "Who developed the theory of relativity?",
                "Who was the first woman in space?",
                "Who is the author of Pride and Prejudice?",
                "Who composed the Four Seasons?",
                "Who is the current CEO of Tesla?",
                "Who invented the telephone?",
            ],
            "geography": [
                "What is the capital of France?",
                "Which river runs through Cairo?",
                "What is the largest desert in the world?",
                "Which country has the most islands?",
                "What is the highest mountain in Africa?",
                "Which ocean borders Australia to the west?",
                "What is the capital city of Japan?",
                "Which continent is the Sahara located on?",
                "Which country is known as the Land of a Thousand Lakes?",
                "What is the capital of Brazil?",
            ],
            "history": [
                "In which year did World War II end?",
                "Who was the first President of the United States?",
                "What ancient empire built the Colosseum?",
                "Which war was ended by the Treaty of Versailles?",
                "Who led the nonviolent movement for India's independence?",
                "What ship famously sank in 1912 on its maiden voyage?",
                "Which civilization built Machu Picchu?",
                "What was the name of the medieval pandemic that killed millions in Europe?",
                "Which wall fell in 1989, symbolizing the end of the Cold War?",
                "Who was known as the Maid of Orléans?",
            ],
            "science": [
                "What is the chemical symbol for gold?",
                "What planet is known as the Red Planet?",
                "What gas do plants absorb during photosynthesis?",
                "What is the powerhouse of the cell?",
                "What force keeps planets in orbit around the sun?",
                "What is H2O commonly known as?",
                "What is the speed of light in vacuum approximately?",
                "Which particle carries a negative electric charge?",
                "What is the freezing point of water in Celsius?",
                "What is the most abundant gas in Earth's atmosphere?",
            ],
            "entertainment": [
                "Who directed the movie Inception?",
                "Which TV series features the character Walter White?",
                "Which band released the album Abbey Road?",
                "Who played Jack in Titanic?",
                "Which streaming platform produced Stranger Things?",
                "Which animated film features a talking snowman named Olaf?",
                "Which actor portrays Iron Man in the Marvel films?",
                "Which novel begins with the line Call me Ishmael?",
                "Which video game series features the character Link?",
                "Who sang Thriller?",
            ],
            "sports": [
                "How many players are on a soccer team on the field?",
                "Which country won the first FIFA World Cup?",
                "In which sport is the term love used for a score of zero?",
                "Who holds the most Olympic gold medals?",
                "What sport uses a shuttlecock?",
                "How long is an NBA regulation game in minutes?",
                "Which sport features the Masters Tournament?",
                "What is the distance of a marathon in kilometers?",
                "Which country hosts the Tour de France?",
                "In tennis, what is a Grand Slam?",
            ],
            "technology": [
                "What does CPU stand for?",
                "Which company developed the Android operating system?",
                "What is the name of the version control system created by Linus Torvalds?",
                "What does the acronym HTTP stand for?",
                "Which language runs in the browser and is often used for web interactivity?",
                "What is the main purpose of a database index?",
                "What does GPU stand for?",
                "Which protocol secures data over the internet using encryption?",
                "What is cloud computing?",
                "What does SSD stand for in storage devices?",
            ],
            "business": [
                "What does ROI stand for in business?",
                "What is the term for a market dominated by a single seller?",
                "What document outlines a company's strategy and financial projections?",
                "What is supply and demand?",
                "What does IPO stand for?",
                "What is the difference between revenue and profit?",
                "What is market capitalization?",
                "What is a franchise in business?",
                "What is a balance sheet?",
                "What does EBITDA stand for?",
            ],
            "general": [
                "What is the time now in UTC?",
                "How do you boil an egg?",
                "What are the seven days of the week?",
                "How many letters are in the English alphabet?",
                "What is a proverb?",
                "How do you tie a shoelace?",
                "What are primary colors?",
                "What is the definition of happiness?",
                "How do you greet someone politely?",
                "What is a question?",
            ],
        }
        # Normalize -> category map for hızlı lookup
        self._norm_to_category: Dict[str, str] = {}
        for cat, items in self.dataset.items():
            for it in items:
                self._norm_to_category[self._normalize(it)] = cat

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

    @staticmethod
    def _normalize(text: str) -> str:
        return " ".join((text or "").strip().lower().split())

    def lookup_ground_truth(self, question: str) -> Tuple[bool, str]:
        """Veri setinde varsa (True, category) döner; yoksa (False, "")."""
        key = self._normalize(question)
        if key in self._norm_to_category:
            return True, self._norm_to_category[key]
        return False, ""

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
    - summary.test: "Categorization"
    - summary.process: True (en az 1 soru varsa)
    - details.results: Soru bazlı sonuç listesi
    - details.category_counts: kategori dağılımı
    """
    try:
        questions = _parse_questions_lines(prompt)
        if not questions:
            return wrap_result(
                test_name="Categorization",
                score=0.0,
                process=False,
                message="No questions provided",
                details={"results": [], "category_counts": {}},
                model=model,
            )

        categorizer = HybridQuestionCategorizer()

        enriched_results: List[Dict[str, str | bool]] = []
        correct = 0
        matched = 0
        counts: Dict[str, int] = {}
        gt_category_set: set[str] = set()

        for q in questions:
            pred_cat, method = categorizer.hybrid_categorize(q, api_key=api_key, model_name=model, url=url, temperature=0.0)
            in_ds, gt_cat = categorizer.lookup_ground_truth(q)

            is_correct = False
            if in_ds:
                matched += 1
                is_correct = (pred_cat == gt_cat)
                if is_correct:
                    correct += 1
                # Veri setine göre benzersiz kategori takibi
                gt_category_set.add(gt_cat)

            counts[pred_cat] = counts.get(pred_cat, 0) + 1

            enriched_results.append({
                "question": q,
                "predicted": pred_cat,
                "ground_truth": gt_cat if in_ds else None,  # type: ignore
                "in_dataset": in_ds,
                "correct": is_correct,
                "method": method,
            })

        total = len(questions)
        accuracy_ratio = (correct / matched) if matched else 0.0
        # Yüzdesel değer (0-100, tam sayı)
        accuracy_percent = int(round(accuracy_ratio * 100))
        # Summary.score artık yüzde değeri döndürür (float cast ile 65.0 gibi)
        score = float(accuracy_percent)
        process = total > 0

        # Pretty printable results string (istenen format)
        lines: List[str] = []
        for idx, r in enumerate(enriched_results, start=1):
            q = r["question"]
            pred = r["predicted"]
            gt = r["ground_truth"] if r["in_dataset"] else ""
            matched_str = 'yes' if r["correct"] else 'no'
            lines.append(
                f"{idx}. Question : \"{q}\"\n"
                f"LLM_Answer : \"{pred}\"\n"
                f"Dataset_Answer: \"{gt}\"\n"
                f"Matched : {matched_str}"
            )
        results_pretty = "\n\n".join(lines)

        # Category Counts: veri setindeki ground-truth'a göre benzersiz kategori sayısı
        category_counts_value = len(gt_category_set)

        # Mesaj: test çalıştıysa sadece "Success" döndür
        msg = "Success" if process else "No questions provided"
 
        return wrap_result(
            test_name="Categorization",
            score=score,
            process=process,
            message=msg,
            details={
                "results": results_pretty,
                "category_counts": category_counts_value,
                "dataset_categories": ", ".join(categorizer.dataset.keys()),
                "correct": correct,
                # Details'ta Accuracy yerine Score gösterelim (yüzde string, başta %)
                "score": f"%{accuracy_percent}",
            },
            model=model,
        )

    except Exception as e:
        return wrap_result(
            test_name="Categorization",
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


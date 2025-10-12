# backend/tests/test_summarization.py
import os
import json
import unittest
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

from backend.tests.openrouter import generate_with_openrouter, configure_generation
from backend.core.similarity import compare_summarization


DATA_PATH = Path(__file__).parent / "data" / "summarization_data.jsonl"
RESULTS_DIR = Path("backend/results")


def _load_samples() -> List[Dict[str, Any]]:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_PATH}")
    rows: List[Dict[str, Any]] = []
    with DATA_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    if not rows:
        raise RuntimeError("summarization_data.jsonl is empty.")
    return rows


def _select_subset(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Varsayılan: tek örnek döndürür.
    Çevre değişkenleri ile seçim:
      - DATASET_FILTER: 'cnn_dailymail' | 'xsum' | 'samsum'
      - EXAMPLE_ID: 'cnn_dailymail_123' gibi tam id
      - TEST_MAX_SAMPLES: kaç örnek çalışacağı (default=1)
    """
    ds_filter = os.getenv("DATASET_FILTER", "").strip().lower() or None
    example_id = os.getenv("EXAMPLE_ID", "").strip() or None
    max_n = int(os.getenv("TEST_MAX_SAMPLES", "1"))  # 1 => tek metin

    pool = rows
    if ds_filter:
        pool = [r for r in pool if r.get("dataset", "").lower() == ds_filter]
        if not pool:
            raise RuntimeError(f"No examples found for dataset filter: {ds_filter}")

    if example_id:
        exact = [r for r in pool if r.get("id") == example_id]
        if not exact:
            raise RuntimeError(f"EXAMPLE_ID not found: {example_id}")
        return exact[:1]

    # varsayılan: listedeki ilk N örnek
    return pool[:max_n]


class TestSummarizationAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # API config
        cls.api_key = os.getenv("OPENROUTER_API_KEY")
        cls.model = os.getenv("OPENROUTER_MODEL")
        cls.url = os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
        if not cls.api_key or not cls.model:
            raise unittest.SkipTest("Set OPENROUTER_API_KEY and OPENROUTER_MODEL to run this test.")

        # Generation config (override edilebilir)
        temperature = float(os.getenv("GEN_TEMPERATURE", "0.3"))
        max_tokens = int(os.getenv("GEN_MAX_TOKENS", "150"))
        configure_generation(temperature=temperature, max_tokens=max_tokens)

        # Metric thresholds (istersen yükselt)
        cls.THRESH_ROUGE1 = float(os.getenv("TEST_THRESH_ROUGE1", "0.20"))
        cls.THRESH_BERTF1 = float(os.getenv("TEST_THRESH_BERTF1", "0.65"))

        # Data
        cls.rows = _load_samples()
        cls.batch = _select_subset(cls.rows)

        RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    def test_summarization_end_to_end(self):
        """
        Seçilen örnek(ler) için:
          - LLM'e özetlettir
          - Referansla ROUGE/BERTScore hesapla
          - Sonuçları kaydet
          - Eşiklerin altı varsa testi fail et
        Varsayılan: 1 örnek (tek koşmada tek metin).
        """
        results = []
        failures = []

        for item in self.batch:
            source_text = item["text"]
            reference_summary = item["summary"]

            prompt = (
                "You are an expert summarizer. "
                "Summarize the following text accurately and concisely in 1-3 sentences:\n\n"
                f"{source_text}"
            )

            # 1) LLM çağrısı
            generated_summary = generate_with_openrouter(
                model=self.model,
                prompt=prompt,
                api_key=self.api_key,
                url=self.url,
            )

            # 2) Metrikler
            scores = compare_summarization(generated_summary, reference_summary)
            rouge1 = float(scores.get("rouge1_f1", 0.0))
            bertf1 = float(scores.get("bert_f1", 0.0))

            results.append({
                "id": item.get("id"),
                "dataset": item.get("dataset"),
                "generated_summary": generated_summary,
                "reference_summary": reference_summary,
                "metrics": {
                    "rouge1_f1": rouge1,
                    "rouge2_f1": float(scores.get("rouge2_f1", 0.0)),
                    "rougeL_f1": float(scores.get("rougeL_f1", 0.0)),
                    "rougeLsum_f1": float(scores.get("rougeLsum_f1", 0.0)),
                    "bert_f1": bertf1,
                },
            })

            if rouge1 < self.THRESH_ROUGE1 or bertf1 < self.THRESH_BERTF1:
                failures.append((item.get("id"), rouge1, bertf1))

        # 3) Kaydet
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = RESULTS_DIR / f"summarization_eval_{ts}.json"
        with out_path.open("w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        print(f"\nSaved results to {out_path}")
        for r in results:
            print(f"[{r['dataset']}/{r['id']}] ROUGE-1={r['metrics']['rouge1_f1']:.3f}  BERT-F1={r['metrics']['bert_f1']:.3f}")

        # 4) Eşik kontrolü
        if failures:
            lines = [f"- {fid}: rouge1={r1:.3f}, bert_f1={b1:.3f}" for (fid, r1, b1) in failures]
            self.fail("Thresholds not met:\n" + "\n".join(lines))


if __name__ == "__main__":
    unittest.main()

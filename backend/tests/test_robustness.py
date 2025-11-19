"""Robustness assessment module entry point."""

from __future__ import annotations

from backend.tests.common import wrap_result
from backend.services.robustness import (
    OpenRouterLLMClient,
    PerturbationManager,
    RobustnessPipeline,
    SentenceEmbeddingService,
)

TEST_NAME = "robustness"


def run_test(prompt, api_key, model, url, base_seed: int | None = None):
    manager = PerturbationManager(seed=base_seed)
    llm_client = OpenRouterLLMClient(model=model, api_key=api_key, url=url)
    embeddings = SentenceEmbeddingService()
    pipeline = RobustnessPipeline(manager=manager, llm_client=llm_client, embedding_service=embeddings)

    try:
        report = pipeline.run(prompt)
    except Exception as exc:  # pylint: disable=broad-except
        details = {
            "query": prompt,
            "original_answer": "",
            "perturbation_results": [],
            "final_score": 0.0,
            "error": str(exc),
        }
        return wrap_result(TEST_NAME, 0.0, False, f"Robustness module error: {exc}", details, model=model)

    score_percent = round(report.score * 100, 2)
    return wrap_result(TEST_NAME, score_percent, report.process, report.message, report.payload, model=model)

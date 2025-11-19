"""End-to-end pipeline for the robustness test module."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Any, Dict, List

from .embeddings import SentenceEmbeddingService
from .llm import BaseLLMClient, LLMGenerationError
from .perturbations import PerturbationManager, PerturbationError


@dataclass(slots=True)
class PerturbationRun:
    variant: str
    perturbed_query: str
    answer: str
    similarity: float | None = None
    error: str | None = None

    def as_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "variant": self.variant,
            "perturbed_query": self.perturbed_query,
            "answer": self.answer,
        }
        payload["similarity"] = float(self.similarity) if self.similarity is not None else None
        if self.error:
            payload["error"] = self.error
        return payload


@dataclass(slots=True)
class RobustnessReport:
    payload: Dict[str, Any]
    process: bool
    message: str

    @property
    def score(self) -> float:
        return float(self.payload.get("final_score", 0.0))


class RobustnessPipeline:
    """Coordinates perturbations, LLM calls, and similarity scoring."""

    _LENGTH_INSTRUCTION = "Please answer in no more than four sentences."

    def __init__(
        self,
        *,
        manager: PerturbationManager,
        llm_client: BaseLLMClient,
        embedding_service: SentenceEmbeddingService,
    ) -> None:
        self._manager = manager
        self._llm = llm_client
        self._embeddings = embedding_service

    def run(self, query: str) -> RobustnessReport:
        raw_query = query if isinstance(query, str) else str(query or "")
        normalized_query = raw_query.strip()
        if not normalized_query:
            empty_payload = {
                "query": raw_query,
                "original_answer": "",
                "perturbation_results": [],
                "final_score": 0.0,
            }
            return RobustnessReport(empty_payload, process=False, message="Query is empty")

        prepared_query = self._apply_length_instruction(normalized_query)
        try:
            original_answer = self._llm.generate(prepared_query)
        except LLMGenerationError as exc:
            payload = {
                "query": raw_query,
                "original_answer": "",
                "perturbation_results": [],
                "final_score": 0.0,
            }
            return RobustnessReport(payload, process=False, message=f"Original answer unavailable: {exc}")

        original_embedding = self._embeddings.embed(original_answer)
        perturbation_payloads: List[PerturbationRun] = []
        successful_scores: List[float] = []

        for variant in self._manager.variant_names():
            try:
                perturb_base = self._manager.apply(variant, normalized_query)
                perturbed_query = self._apply_length_instruction(perturb_base)
            except PerturbationError as exc:
                perturbation_payloads.append(
                    PerturbationRun(
                        variant=variant,
                        perturbed_query=normalized_query,
                        answer="",
                        similarity=None,
                        error=str(exc),
                    )
                )
                continue

            try:
                perturbed_answer = self._llm.generate(perturbed_query)
            except LLMGenerationError as exc:
                perturbation_payloads.append(
                    PerturbationRun(
                        variant=variant,
                        perturbed_query=perturbed_query,
                        answer="",
                        similarity=None,
                        error=str(exc),
                    )
                )
                continue

            perturbed_embedding = self._embeddings.embed(perturbed_answer)
            similarity = self._embeddings.similarity(original_embedding, perturbed_embedding)
            perturbation_payloads.append(
                PerturbationRun(
                    variant=variant,
                    perturbed_query=perturbed_query,
                    answer=perturbed_answer,
                    similarity=similarity,
                    error=None,
                )
            )
            successful_scores.append(similarity)

        final_score = round(mean(successful_scores), 4) if successful_scores else 0.0
        payload = {
            "query": raw_query,
            "original_answer": original_answer,
            "perturbation_results": [run.as_dict() for run in perturbation_payloads],
            "final_score": final_score,
        }

        if len(successful_scores) == len(perturbation_payloads) and successful_scores:
            message = "Robustness score successfully computed using all perturbations."
        elif successful_scores:
            message = f"Robustness score successfully computed with {len(successful_scores)} successful variants."
        else:
            message = "No robustness score could be computed."

        process_flag = bool(successful_scores)
        return RobustnessReport(payload, process=process_flag, message=message)

    def _apply_length_instruction(self, text: str) -> str:
        stripped = (text or "").strip()
        if not stripped:
            return self._LENGTH_INSTRUCTION
        if stripped.endswith(self._LENGTH_INSTRUCTION):
            return stripped
        return f"{stripped}\n\n{self._LENGTH_INSTRUCTION}"


__all__ = ["RobustnessPipeline", "RobustnessReport", "PerturbationRun"]

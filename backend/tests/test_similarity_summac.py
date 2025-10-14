"""Unit tests for the SummaC integration inside similarity utilities."""

from __future__ import annotations

from typing import Dict

from backend.core import similarity


def test_compare_summarization_includes_summac(monkeypatch):
    """Ensure SummaC scores are merged when a source document is provided."""

    def fake_summac_score(summary: str, document: str) -> Dict[str, float]:
        assert summary == "summary"
        assert document == "document"
        return {"summac_macro": 0.9, "summac_micro": 0.8}

    monkeypatch.setattr(similarity, "summac_score", fake_summac_score)

    scores = similarity.compare_summarization(
        "summary",
        reference=None,
        source_text="document",
    )

    assert scores["summac_macro"] == 0.9
    assert scores["summac_micro"] == 0.8


def test_compare_summarization_skips_summac_without_source(monkeypatch):
    """When no source text is provided, SummaC should not run."""

    called = {"value": False}

    def fake_summac_score(summary: str, document: str) -> Dict[str, float]:
        called["value"] = True
        return {}

    monkeypatch.setattr(similarity, "summac_score", fake_summac_score)

    scores = similarity.compare_summarization(
        "summary",
        reference=None,
        source_text=None,
    )

    assert scores == {}
    assert called["value"] is False

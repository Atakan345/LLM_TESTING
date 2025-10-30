"""Unit tests for LLM judge helpers in summarization test module."""

from __future__ import annotations

import json

import pytest

from backend.tests.test_summarization import (
    JUDGE_METRICS,
    _parse_judge_scores,
    _scale_judge_scores,
)


def test_parse_judge_scores_accepts_code_fence():
    payload = {
        "relevance": {"score": 5, "explanation": "Strongly covers key facts."},
        "coherence": {"score": 4, "explanation": "Flows well overall."},
        "factual_consistency": {"score": 4, "explanation": "Minor omissions only."},
        "conciseness": {"score": 3, "explanation": "Could be shorter."},
        "overall_quality": {"score": 4, "explanation": "Solid summary."},
    }
    text = "```json\n" + json.dumps(payload) + "\n```"
    scores = _parse_judge_scores(text)
    for metric in JUDGE_METRICS:
        assert scores[metric]["score"] == float(payload[metric]["score"])
        assert scores[metric]["explanation"] == payload[metric]["explanation"]


def test_parse_judge_scores_raises_on_missing_json():
    with pytest.raises(ValueError):
        _parse_judge_scores("No JSON here")


def test_parse_judge_scores_handles_plain_numbers():
    payload = {"relevance": 5, "coherence": 4}
    result = _parse_judge_scores(json.dumps(payload))
    assert result["relevance"]["score"] == 5.0
    assert result["relevance"]["explanation"] is None
    assert result["coherence"]["score"] == 4.0


def test_parse_judge_scores_coerces_string_numbers():
    payload = {
        "relevance": {"score": "5", "explanation": "Strong coverage."},
        "coherence": {"score": "3"},
        "factual_consistency": "4",
    }
    result = _parse_judge_scores(json.dumps(payload))
    assert result["relevance"]["score"] == 5.0
    assert result["relevance"]["explanation"] == "Strong coverage."
    assert result["coherence"]["score"] == 3.0
    assert result["factual_consistency"]["score"] == 4.0


def test_scale_judge_scores_maps_range():
    parsed = {
        "relevance": {"score": 1, "explanation": "Irrelevant."},
        "coherence": {"score": 3, "explanation": "Acceptable logic."},
        "factual_consistency": {"score": 5, "explanation": "Fully accurate."},
    }
    scaled = _scale_judge_scores(parsed)
    assert scaled["relevance"] == pytest.approx(0.0)
    assert scaled["coherence"] == pytest.approx(0.5)
    assert scaled["factual_consistency"] == pytest.approx(1.0)

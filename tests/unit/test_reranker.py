"""Unit tests for MultilingualReranker — T016."""
from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch


def _make_candidates(n=5):
    return [
        {
            "content": f"Content {i}",
            "source_file": f"doc{i}.txt",
            "language": "en",
            "score": 0.9 - i * 0.1,
        }
        for i in range(n)
    ]


@pytest.fixture()
def reranker():
    fake_model = MagicMock()
    # Return scores in reverse order so reranker must sort
    fake_model.predict.return_value = [0.1, 0.5, 0.9, 0.3, 0.7]

    with patch("src.core.reranker.CrossEncoder", return_value=fake_model):
        import src.core.reranker as rerank_mod
        rerank_mod.MultilingualReranker._instance = None
        from src.core.reranker import MultilingualReranker
        inst = MultilingualReranker()
        yield inst, fake_model
        rerank_mod.MultilingualReranker._instance = None


def test_rerank_returns_top_n(reranker):
    """rerank() must return exactly top_n results."""
    inst, _ = reranker
    candidates = _make_candidates(5)
    results = inst.rerank("query", candidates, top_n=3)
    assert len(results) == 3


def test_rerank_results_sorted_by_score_descending(reranker):
    """rerank() results must be sorted by rerank_score descending."""
    inst, model = reranker
    model.predict.return_value = [0.1, 0.5, 0.9, 0.3, 0.7]
    candidates = _make_candidates(5)
    results = inst.rerank("query", candidates, top_n=5)
    scores = [r["rerank_score"] for r in results]
    assert scores == sorted(scores, reverse=True), f"Results not sorted: {scores}"


def test_rerank_adds_rerank_score_field(reranker):
    """rerank() must add rerank_score to each returned candidate."""
    inst, _ = reranker
    candidates = _make_candidates(3)
    results = inst.rerank("query", candidates, top_n=3)
    for r in results:
        assert "rerank_score" in r


def test_rerank_cross_lingual_pair_receives_nonzero_score(reranker):
    """A cross-lingual (FR query, EN passage) pair must receive a non-zero score."""
    inst, model = reranker
    model.predict.return_value = [0.75]
    candidates = [
        {
            "content": "Paris is the capital of France.",
            "source_file": "en_doc.txt",
            "language": "en",
            "score": 0.8,
        }
    ]
    results = inst.rerank(
        "Quelle est la capitale de la France?", candidates, top_n=1
    )
    assert len(results) == 1
    assert results[0]["rerank_score"] != 0


def test_rerank_empty_candidates_returns_empty(reranker):
    """rerank() with empty candidates must return empty list without error."""
    inst, _ = reranker
    results = inst.rerank("query", [], top_n=3)
    assert results == []


def test_reranker_singleton():
    """MultilingualReranker.get() must return the same instance on repeated calls."""
    with patch("src.core.reranker.CrossEncoder", return_value=MagicMock()):
        import src.core.reranker as rerank_mod
        rerank_mod.MultilingualReranker._instance = None
        from src.core.reranker import MultilingualReranker

        a = MultilingualReranker.get()
        b = MultilingualReranker.get()
        assert a is b
        rerank_mod.MultilingualReranker._instance = None

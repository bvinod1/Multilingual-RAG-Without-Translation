"""Unit tests for MultilingualRetriever — T015."""
from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch


def _make_fake_chroma_results(n: int = 5):
    ids = [[f"id-{i}" for i in range(n)]]
    documents = [[f"Document text {i}" for i in range(n)]]
    metadatas = [[{"source_file": f"doc{i}.txt", "language": "en"} for i in range(n)]]
    # Distances in ascending order (closest first); cosine distance
    distances = [[i * 0.1 for i in range(n)]]
    return {
        "ids": ids,
        "documents": documents,
        "metadatas": metadatas,
        "distances": distances,
    }


@pytest.fixture()
def retriever():
    fake_collection = MagicMock()
    fake_collection.query.return_value = _make_fake_chroma_results(5)

    fake_client = MagicMock()
    fake_client.get_or_create_collection.return_value = fake_collection

    fake_embedder = MagicMock()
    fake_embedder.embed_query.return_value = [0.1] * 1024

    with (
        patch("src.core.retriever.chromadb.PersistentClient", return_value=fake_client),
        patch("src.core.retriever.MultilingualEmbedder") as mock_emb_cls,
    ):
        mock_emb_cls.get.return_value = fake_embedder
        from src.core.retriever import MultilingualRetriever
        inst = MultilingualRetriever()
        inst._collection = fake_collection
        yield inst, fake_collection, fake_embedder


def test_retrieve_returns_top_k_results(retriever):
    """retrieve() must return exactly top_k results."""
    inst, collection, _ = retriever
    collection.query.return_value = _make_fake_chroma_results(10)
    results = inst.retrieve("test query", top_k=5)
    assert len(results) == 5


def test_retrieve_result_has_required_fields(retriever):
    """Each result must have content, source_file, language, score fields."""
    inst, _, _ = retriever
    results = inst.retrieve("test query", top_k=3)
    for r in results:
        assert "content" in r
        assert "source_file" in r
        assert "language" in r
        assert "score" in r


def test_retrieve_no_language_filter_applied(retriever):
    """retrieve() must NOT filter results by language."""
    inst, collection, _ = retriever
    multi_lang_results = {
        "ids": [["id0", "id1", "id2"]],
        "documents": [["English text", "Texte français", "日本語テキスト"]],
        "metadatas": [
            [
                {"source_file": "en.txt", "language": "en"},
                {"source_file": "fr.txt", "language": "fr"},
                {"source_file": "ja.txt", "language": "ja"},
            ]
        ],
        "distances": [[0.1, 0.2, 0.3]],
    }
    collection.query.return_value = multi_lang_results
    results = inst.retrieve("query", top_k=3)
    languages = {r["language"] for r in results}
    assert len(languages) == 3, "All three language chunks must be returned without filtering"


def test_retrieve_scores_are_cosine_similarity(retriever):
    """score must equal 1 - distance (cosine similarity from cosine distance)."""
    inst, collection, _ = retriever
    collection.query.return_value = _make_fake_chroma_results(3)
    results = inst.retrieve("query", top_k=3)
    expected_scores = [1 - i * 0.1 for i in range(3)]
    for result, expected in zip(results, expected_scores):
        assert abs(result["score"] - expected) < 0.001


def test_retrieve_calls_embed_query(retriever):
    """retrieve() must embed the query using MultilingualEmbedder."""
    inst, _, embedder = retriever
    inst.retrieve("some question", top_k=2)
    embedder.embed_query.assert_called_once_with("some question")

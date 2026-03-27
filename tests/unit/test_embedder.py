"""Unit tests for MultilingualEmbedder — T014."""
from __future__ import annotations

import math
import pytest
from unittest.mock import MagicMock, patch


def _make_fake_model(dim: int = 1024):
    """Return a mock SentenceTransformer that returns normalised vectors."""
    import numpy as np

    model = MagicMock()

    def fake_encode(text_or_texts, normalize_embeddings=True, batch_size=32):
        if isinstance(text_or_texts, list):
            vecs = np.random.randn(len(text_or_texts), dim).astype("float32")
        else:
            vecs = np.random.randn(dim).astype("float32")
        if normalize_embeddings:
            if vecs.ndim == 1:
                vecs = vecs / (np.linalg.norm(vecs) + 1e-8)
            else:
                norms = np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-8
                vecs = vecs / norms
        return vecs

    model.encode.side_effect = fake_encode
    return model


@pytest.fixture()
def embedder():
    with patch("src.core.embedder.SentenceTransformer", return_value=_make_fake_model()):
        # Reset singleton so we get a fresh instance per test
        import src.core.embedder as emb_mod
        emb_mod.MultilingualEmbedder._instance = None
        from src.core.embedder import MultilingualEmbedder
        inst = MultilingualEmbedder()
        yield inst
        emb_mod.MultilingualEmbedder._instance = None


def test_embed_query_applies_query_prefix(embedder):
    """embed_query must call model.encode with 'query: ' prefix."""
    embedder.embed_query("What is the capital of France?")
    call_args = embedder.model.encode.call_args[0][0]
    assert call_args.startswith("query: ")


def test_embed_passage_applies_passage_prefix(embedder):
    """embed_passage must call model.encode with 'passage: ' prefix."""
    embedder.embed_passage("Paris is the capital of France.")
    call_args = embedder.model.encode.call_args[0][0]
    assert call_args.startswith("passage: ")


def test_embed_query_returns_list_of_floats(embedder):
    """embed_query must return a list of floats."""
    result = embedder.embed_query("Hello")
    assert isinstance(result, list)
    assert all(isinstance(v, float) for v in result)


def test_embed_query_vector_length(embedder):
    """embed_query must return a vector of length 1024."""
    result = embedder.embed_query("Hello world")
    assert len(result) == 1024


def test_embed_passage_vector_length(embedder):
    """embed_passage must return a vector of length 1024."""
    result = embedder.embed_passage("Some document text.")
    assert len(result) == 1024


def test_embed_query_is_normalised(embedder):
    """embed_query vector must be L2-normalised (norm ≈ 1.0)."""
    import numpy as np

    result = embedder.embed_query("Test normalisation")
    norm = np.linalg.norm(result)
    assert abs(norm - 1.0) < 0.01, f"Expected norm ≈ 1.0, got {norm}"


def test_embed_passages_batch_returns_correct_count(embedder):
    """embed_passages_batch must return array with one row per input text."""
    texts = ["Text one", "Text two", "Text three"]
    result = embedder.embed_passages_batch(texts)
    assert result.shape[0] == 3
    assert result.shape[1] == 1024


def test_singleton_returns_same_instance():
    """MultilingualEmbedder.get() must return the same object on repeated calls."""
    with patch("src.core.embedder.SentenceTransformer", return_value=_make_fake_model()):
        import src.core.embedder as emb_mod
        emb_mod.MultilingualEmbedder._instance = None
        from src.core.embedder import MultilingualEmbedder

        a = MultilingualEmbedder.get()
        b = MultilingualEmbedder.get()
        assert a is b
        emb_mod.MultilingualEmbedder._instance = None

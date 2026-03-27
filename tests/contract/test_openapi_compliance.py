"""Contract tests: validate FastAPI route shapes match specs/openapi.yaml."""
from __future__ import annotations

import yaml
import pytest
from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app, raise_server_exceptions=False)


def _load_spec() -> dict:
    with open("specs/openapi.yaml") as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------
# POST /chat contract
# ---------------------------------------------------------------------------

def test_chat_returns_required_fields(monkeypatch):
    """POST /chat response must contain all required ChatResponse fields."""
    from unittest.mock import MagicMock, patch

    fake_sources = [
        {
            "content": "Paris is the capital of France.",
            "source_file": "test.txt",
            "language": "en",
            "rerank_score": 0.9,
            "score": 0.8,
        }
    ]

    with (
        patch("src.api.routes.chat.retriever") as mock_retriever,
        patch("src.api.routes.chat.reranker") as mock_reranker,
        patch("src.api.routes.chat.generator") as mock_generator,
    ):
        mock_retriever.retrieve.return_value = fake_sources
        mock_reranker.rerank.return_value = fake_sources
        mock_generator.generate.return_value = "La capitale de la France est Paris."

        resp = client.post("/chat", json={"query": "Quelle est la capitale?"})

    assert resp.status_code == 200
    body = resp.json()
    assert "answer" in body
    assert "sources" in body
    assert "detected_query_language" in body
    assert "latency_ms" in body


def test_chat_source_fields():
    """Each source object must contain content, source_file, language, relevance_score."""
    from unittest.mock import patch

    fake_sources = [
        {
            "content": "Paris is the capital.",
            "source_file": "doc.txt",
            "language": "en",
            "rerank_score": 0.85,
            "score": 0.75,
        }
    ]

    with (
        patch("src.api.routes.chat.retriever") as mock_retriever,
        patch("src.api.routes.chat.reranker") as mock_reranker,
        patch("src.api.routes.chat.generator") as mock_generator,
    ):
        mock_retriever.retrieve.return_value = fake_sources
        mock_reranker.rerank.return_value = fake_sources
        mock_generator.generate.return_value = "Paris."

        resp = client.post("/chat", json={"query": "Capital?"})

    assert resp.status_code == 200
    sources = resp.json()["sources"]
    assert len(sources) >= 1
    for src in sources:
        assert "content" in src
        assert "source_file" in src
        assert "language" in src
        assert "relevance_score" in src


def test_chat_empty_query_returns_422():
    """Empty query must return 422 validation error."""
    resp = client.post("/chat", json={"query": ""})
    assert resp.status_code == 422


def test_chat_invalid_top_k_returns_422():
    """top_k outside [1,20] must return 422."""
    resp = client.post("/chat", json={"query": "Hello", "top_k": 0})
    assert resp.status_code == 422
    resp2 = client.post("/chat", json={"query": "Hello", "top_k": 21})
    assert resp2.status_code == 422


# ---------------------------------------------------------------------------
# POST /ingest contract
# ---------------------------------------------------------------------------

def test_ingest_returns_required_fields():
    """POST /ingest response must contain chunks_indexed and languages_detected."""
    from unittest.mock import patch

    with patch("src.api.routes.ingest.pipeline") as mock_pipeline:
        mock_pipeline.ingest.return_value = {
            "chunks_indexed": 5,
            "languages_detected": ["en"],
        }

        resp = client.post(
            "/ingest",
            files=[("files", ("test.txt", b"Hello world. This is a test.", "text/plain"))],
        )

    assert resp.status_code == 200
    body = resp.json()
    assert "chunks_indexed" in body
    assert "languages_detected" in body
    assert isinstance(body["chunks_indexed"], int)
    assert isinstance(body["languages_detected"], list)


def test_ingest_multi_language_files():
    """POST /ingest with multiple files must aggregate chunks_indexed."""
    from unittest.mock import patch

    results = iter([
        {"chunks_indexed": 3, "languages_detected": ["en"]},
        {"chunks_indexed": 4, "languages_detected": ["fr"]},
        {"chunks_indexed": 2, "languages_detected": ["ja"]},
    ])

    with patch("src.api.routes.ingest.pipeline") as mock_pipeline:
        mock_pipeline.ingest.side_effect = lambda *a, **kw: next(results)

        resp = client.post(
            "/ingest",
            files=[
                ("files", ("en.txt", b"English text here.", "text/plain")),
                ("files", ("fr.txt", "Texte français ici.".encode(), "text/plain")),
                ("files", ("ja.txt", "日本語テキスト".encode(), "text/plain")),
            ],
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["chunks_indexed"] == 9
    assert set(body["languages_detected"]) == {"en", "fr", "ja"}


# ---------------------------------------------------------------------------
# GET /health contract
# ---------------------------------------------------------------------------

def test_health_returns_ok():
    """GET /health must return 200 with {"status": "ok"}."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_openapi_json_is_valid():
    """FastAPI's /openapi.json must be reachable and parseable."""
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert "openapi" in schema
    assert "paths" in schema

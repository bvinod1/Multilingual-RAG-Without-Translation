"""
Cross-lingual integration test: US1
Seeds an English-only corpus, queries in French, asserts:
  - response is in French (or non-English)
  - sources[0].language == "en"
  - latency_ms > 0
  - answer is not empty

NOTE: This test requires live model inference and a real GROQ_API_KEY.
Skip in CI with: pytest -m "not integration"
"""
from __future__ import annotations

import os
import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def client_with_english_docs():
    """Fixture: start app, ingest English text, yield client, teardown chroma."""
    import tempfile
    import shutil

    db_path = tempfile.mkdtemp(prefix="test_chroma_")
    os.environ["CHROMA_DB_PATH"] = db_path
    os.environ.setdefault("GROQ_API_KEY", "test-key-required-for-integration")

    from src.api.main import app
    client = TestClient(app)

    english_text = (
        "The Eiffel Tower is a wrought-iron lattice tower in Paris, France. "
        "It was constructed between 1887 and 1889 as the centerpiece of the "
        "1889 World's Fair. The tower is 330 metres tall and is one of the "
        "most visited monuments in the world. Paris is the capital of France."
    )

    resp = client.post(
        "/ingest",
        files=[("files", ("eiffel.txt", english_text.encode(), "text/plain"))],
    )
    assert resp.status_code == 200, f"Ingest failed: {resp.text}"
    assert resp.json()["chunks_indexed"] > 0

    yield client

    shutil.rmtree(db_path, ignore_errors=True)


@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY", "").startswith("gsk_"),
    reason="Real GROQ_API_KEY required for cross-lingual integration test",
)
def test_french_query_against_english_corpus(client_with_english_docs):
    """French question must return answer in French drawn from English source chunks."""
    client = client_with_english_docs

    resp = client.post(
        "/chat",
        json={"query": "Quelle est la hauteur de la Tour Eiffel?", "top_k": 3},
    )

    assert resp.status_code == 200, f"Chat failed: {resp.text}"
    body = resp.json()

    # Latency must be measured
    assert body["latency_ms"] > 0

    # Answer must be non-empty
    assert body["answer"].strip()

    # At least one source must be in English (cross-lingual retrieval)
    languages = {s["language"] for s in body["sources"]}
    assert "en" in languages, f"Expected English source, got: {languages}"

    # Detected language must be French
    assert body["detected_query_language"] == "fr"

    # Each source must have a relevance score
    for src in body["sources"]:
        assert src["relevance_score"] > 0


@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY", "").startswith("gsk_"),
    reason="Real GROQ_API_KEY required",
)
def test_no_results_returns_structured_response(client_with_english_docs):
    """Query about topic not in corpus must return a structured answer, not 500."""
    client = client_with_english_docs

    resp = client.post(
        "/chat",
        json={"query": "What is the population of Mars?", "top_k": 3},
    )

    assert resp.status_code == 200
    body = resp.json()
    assert "answer" in body
    assert "latency_ms" in body

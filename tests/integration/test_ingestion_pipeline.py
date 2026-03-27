"""
Integration test for multilingual ingestion pipeline — US2.
Uploads English, French, and Japanese files and asserts all are indexed.

NOTE: Requires live model inference. Skip with: pytest -m "not integration"
"""
from __future__ import annotations

import os
import shutil
import tempfile

import pytest

pytestmark = pytest.mark.integration

EN_TEXT = (
    "The Eiffel Tower is located in Paris, France. "
    "It was built between 1887 and 1889 for the 1889 World's Fair. "
    "The tower stands 330 metres tall."
)

FR_TEXT = (
    "La Tour Eiffel est située à Paris, en France. "
    "Elle a été construite entre 1887 et 1889. "
    "La tour mesure 330 mètres de hauteur."
)

JA_TEXT = (
    "エッフェル塔はフランスのパリにあります。"
    "1887年から1889年にかけて建設されました。"
    "塔の高さは330メートルです。"
)


@pytest.fixture(scope="module")
def ingest_client():
    db_path = tempfile.mkdtemp(prefix="test_ingest_chroma_")
    os.environ["CHROMA_DB_PATH"] = db_path
    os.environ.setdefault("GROQ_API_KEY", "test-key")

    from src.api.main import app
    from fastapi.testclient import TestClient

    client = TestClient(app)
    yield client
    shutil.rmtree(db_path, ignore_errors=True)


@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY", "").startswith("gsk_"),
    reason="Real GROQ_API_KEY required for ingestion integration test",
)
def test_ingest_three_languages(ingest_client):
    """Ingesting EN, FR, JA files must report all three language codes."""
    resp = ingest_client.post(
        "/ingest",
        files=[
            ("files", ("en.txt", EN_TEXT.encode(), "text/plain")),
            ("files", ("fr.txt", FR_TEXT.encode(), "text/plain")),
            ("files", ("ja.txt", JA_TEXT.encode(), "text/plain")),
        ],
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["chunks_indexed"] >= 3
    langs = set(body["languages_detected"])
    assert "en" in langs
    assert "fr" in langs
    assert "ja" in langs


@pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY", "").startswith("gsk_"),
    reason="Real GROQ_API_KEY required",
)
def test_empty_file_returns_zero_chunks(ingest_client):
    """Uploading an empty file must return zero chunks, not crash."""
    resp = ingest_client.post(
        "/ingest",
        files=[("files", ("empty.txt", b"   ", "text/plain"))],
    )
    assert resp.status_code == 200
    assert resp.json()["chunks_indexed"] == 0


def test_ingest_no_model_mocked(ingest_client):
    """Ingest with mocked pipeline must succeed and aggregate correctly."""
    from unittest.mock import patch

    with patch("src.api.routes.ingest.pipeline") as mock_pipeline:
        mock_pipeline.ingest.return_value = {
            "chunks_indexed": 4,
            "languages_detected": ["en"],
        }
        resp = ingest_client.post(
            "/ingest",
            files=[("files", ("test.txt", b"Hello world test.", "text/plain"))],
        )

    assert resp.status_code == 200
    assert resp.json()["chunks_indexed"] == 4
    assert "en" in resp.json()["languages_detected"]

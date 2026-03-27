from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_health_returns_200() -> None:
    response = client.get("/health")
    assert response.status_code == 200


def test_health_body_status_ok() -> None:
    response = client.get("/health")
    assert response.json() == {"status": "ok"}


def test_health_content_type_json() -> None:
    response = client.get("/health")
    assert "application/json" in response.headers["content-type"]

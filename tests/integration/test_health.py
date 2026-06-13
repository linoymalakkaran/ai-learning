from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"]
    assert body["index_loaded"] is True
    assert body["llm_provider"] == "deterministic"


def test_health_when_no_index(empty_index_client: TestClient) -> None:
    response = empty_index_client.get("/health")
    assert response.status_code == 200
    assert response.json()["index_loaded"] is False

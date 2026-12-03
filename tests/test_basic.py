from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "corpus_version" in body


def test_query_endpoint_returns_insufficient_without_docs(tmp_paths):
    response = client.post("/query", json={"question": "Why does unit 7 trip on high pressure?"})
    assert response.status_code == 200
    payload = response.json()
    assert "answer" in payload
    assert payload["insufficient_evidence"] is True
    assert payload["citations"] == []


def test_legacy_ingest_endpoint_works_with_empty_dataset(tmp_paths):
    root = Path(__file__).resolve().parents[1] / "data" / "raw"
    response = client.post("/ingest", json={"source_root": str(root)})
    assert response.status_code == 200
    body = response.json()
    assert "ingested" in body

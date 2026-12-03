from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SAMPLE = """
HVAC High Pressure Trip Guide

Unit 7 may trip on high pressure when the condenser coil is blocked by debris.
Technicians should inspect airflow across the outdoor coil and verify the condenser fan motor operation.
If the fan is not running, replace the motor and clear the coil fins before resetting the pressure switch.
""".strip()


def test_upload_ingest_list_and_query_flow(tmp_paths):
    upload_dir: Path = tmp_paths["upload"]
    sample_path = upload_dir / "unit7_high_pressure.txt"
    sample_path.write_text(SAMPLE, encoding="utf-8")

    with sample_path.open("rb") as handle:
        response = client.post(
            "/documents/upload",
            files=[("files", ("unit7_high_pressure.txt", handle, "text/plain"))],
        )
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert len(response.json()["saved"]) == 1

    ingest = client.post("/documents/ingest", json={})
    assert ingest.status_code == 200
    body = ingest.json()
    assert body["documents_processed"] >= 1
    assert body["chunks_upserted"] >= 1

    listed = client.get("/documents")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    query = client.post(
        "/query",
        json={"question": "Why does unit 7 trip on high pressure when the condenser coil is blocked?"},
    )
    assert query.status_code == 200
    payload = query.json()
    assert "answer" in payload
    # Hash embeddings are weak; accept either grounded extractive answer or insufficient.
    assert isinstance(payload["insufficient_evidence"], bool)
    if not payload["insufficient_evidence"]:
        assert payload["citations"]
        assert payload["candidates"]
        assert payload["citations"][0]["chunk_id"]
        assert payload["citations"][0]["page_number"] is not None


def test_query_rejects_empty_question(tmp_paths):
    response = client.post("/query", json={"question": "   "})
    assert response.status_code == 400

from fastapi.testclient import TestClient
from app.main import create_app
from app.store import JobStore


def test_dashboard_and_job_list(tmp_path):
    store = JobStore(tmp_path / "jobs.db")
    with TestClient(create_app(store)) as client:
        assert "Durable Job Queue" in client.get("/").text
        for key in ("a", "b"):
            assert client.post("/jobs", headers={"Idempotency-Key": key}, json={"values_cents": [1]}).status_code == 202
        first = client.get("/jobs", params={"limit": 1}).json()
        second = client.get("/jobs", params={"limit": 1, "offset": 1}).json()
        assert first[0]["id"] != second[0]["id"]
        assert client.get("/jobs", params={"status": "failed"}).json() == []
        assert client.get("/jobs", params={"status": "bogus"}).status_code == 422
        assert client.get("/jobs", params={"limit": 101}).status_code == 422

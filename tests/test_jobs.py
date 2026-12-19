import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.store import JobStore
from app.worker import run_one


@pytest.fixture
def store(tmp_path):
    queue = JobStore(tmp_path / "jobs.db")
    queue.initialize()
    return queue


def test_api_and_worker(store):
    with TestClient(create_app(store)) as client:
        response = client.post("/jobs", json={"values_cents": [10, -5, 25]}, headers={"Idempotency-Key": "order-1"})
        assert response.status_code == 202
        job = response.json()
        assert job["status"] == "queued"
        assert run_one(store)
        done = client.get(response.headers["Location"]).json()
        assert done["status"] == "succeeded"
        assert done["result"] == {"count": 3, "sum_cents": 30, "min_cents": -5, "max_cents": 25}
        again = client.post("/jobs", json={"values_cents": [10, -5, 25]}, headers={"Idempotency-Key": "order-1"})
        assert again.status_code == 200 and again.json()["id"] == job["id"]
        assert client.post("/jobs", json={"values_cents": [11]}, headers={"Idempotency-Key": "order-1"}).status_code == 409
        assert client.get("/jobs/missing").status_code == 404


def test_reject_invalid_request(store):
    with TestClient(create_app(store)) as client:
        for values in ([], [1.2], ["1"], [True]):
            assert client.post("/jobs", json={"values_cents": values}, headers={"Idempotency-Key": "x"}).status_code == 422
        assert client.post("/jobs", json={"values_cents": [1]}).status_code == 422


def test_concurrent_submission_and_claim(store):
    with ThreadPoolExecutor(max_workers=8) as pool:
        submitted = list(pool.map(lambda _: store.submit("same", {"values_cents": [1]}), range(8)))
        assert sum(created for _, created in submitted) == 1
        assert len({job["id"] for job, _ in submitted}) == 1
        claims = list(pool.map(lambda _: store.claim(), range(8)))
        assert sum(claim is not None for claim in claims) == 1


def test_retry_and_exhaustion(store):
    job, _ = store.submit("retry", {"values_cents": [1]}, max_attempts=2)
    start = time.time() + 1
    _, token = store.claim(now=start)
    assert store.fail(job["id"], token, "temporary", now=start)
    assert store.claim(now=start + 0.5) is None
    _, second = store.claim(now=start + 1)
    assert store.fail(job["id"], second, "again", now=start + 1)
    assert store.get(job["id"])["status"] == "failed"
    assert store.claim(now=start + 100) is None


def test_lease_recovery_rejects_stale_worker(store):
    job, _ = store.submit("lease", {"values_cents": [1]})
    start = time.time() + 1
    _, stale = store.claim(lease_seconds=1, now=start)
    _, current = store.claim(now=start + 2)
    assert stale != current
    assert not store.finish(job["id"], stale, {"stale": True}, now=start + 2)
    assert store.finish(job["id"], current, {"ok": True}, now=start + 2)
    assert store.get(job["id"])["attempts"] == 2


def test_expired_last_attempt_is_failed(store):
    job, _ = store.submit("expired", {"values_cents": [1]}, max_attempts=1)
    start = time.time() + 1
    store.claim(lease_seconds=1, now=start)
    assert store.claim(now=start + 2) is None
    assert store.get(job["id"])["status"] == "failed"


def test_worker_exception_is_retriable(store):
    job, _ = store.submit("error", {"values_cents": [1]})

    def broken(_):
        raise RuntimeError("private exception")

    assert run_one(store, broken)
    assert store.get(job["id"])["status"] == "queued"
    assert store.get(job["id"])["error"] == "Job execution failed"


def test_cancel_is_idempotent_and_counted(store):
    with TestClient(create_app(store)) as client:
        job = client.post("/jobs", json={"values_cents": [1]}, headers={"Idempotency-Key": "cancel"}).json()
        for _ in range(2):
            assert client.post(f'/jobs/{job["id"]}/cancel').json()["status"] == "cancelled"
        assert not run_one(store)
        assert client.get("/stats").json() == {"queued": 0, "running": 0, "succeeded": 0, "failed": 0, "cancelled": 1}
        assert client.post("/jobs/missing/cancel").status_code == 404


def test_cannot_cancel_running_job(store):
    job, _ = store.submit("running", {"values_cents": [1]})
    store.claim()
    with TestClient(create_app(store)) as client:
        assert client.post(f'/jobs/{job["id"]}/cancel').status_code == 409


@pytest.mark.parametrize("attempts", [0, -1, True, 1.5])
def test_store_rejects_invalid_attempt_budget(store, attempts):
    with pytest.raises(ValueError, match="max_attempts"):
        store.submit("invalid", {"values_cents": [1]}, max_attempts=attempts)
    assert store.list_jobs() == []


@pytest.mark.parametrize("lease", [0, -1, float("inf"), float("nan"), True])
def test_invalid_lease_does_not_claim_job(store, lease):
    job, _ = store.submit("lease-guard", {"values_cents": [1]})
    with pytest.raises(ValueError, match="lease_seconds"):
        store.claim(lease_seconds=lease)
    assert store.get(job["id"])["status"] == "queued"
    assert store.get(job["id"])["attempts"] == 0

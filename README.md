# Durable Job Queue

A FastAPI API and a separate worker for persistent jobs. Submit a job, poll its status, cancel a queued job or inspect queue statistics. The example handler aggregates integer monetary amounts; the focus is scheduling and failure recovery.

## Run

```bash
docker compose up --build
```

Open http://localhost:8000 for the queue dashboard or /docs for Swagger. Or install requirements-dev.txt in a virtual environment and run `uvicorn app.main:app` and `python -m app.worker` in separate terminals.

```bash
curl -i -X POST http://localhost:8000/jobs \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: report-001' \
  -d '{"values_cents":[1200,3400,-500],"max_attempts":3}'
```

The first submission returns 202 and Location. The same key and payload return the original job (200); different payload under the same key returns 409. GET /jobs/{id} returns status and result. POST /jobs/{id}/cancel cancels a queued job; running jobs are not interrupted. GET /stats returns counts by state.

## Dashboard

Submit sample jobs, inspect counts and filter recent jobs by state. A queued job can be cancelled from its row. The dashboard refreshes automatically every three seconds; a worker must be running for execution.

`GET /jobs?status=queued&limit=50&offset=0` returns a bounded page of jobs, newest first. Offset pagination is intended for this small single-user demo; under concurrent submissions a page may shift.

## Architecture

API → SQLite queue ← worker. Both processes share a database. The worker claims a job in a short atomic write transaction, then releases the DB lock before execution. It writes results only while it owns a valid lease. Expired claims can be recovered, exhausted jobs fail, and handler failures trigger bounded exponential backoff.

Delivery is at least once, not exactly once. A crash after execution may cause re-execution. The demo handler is pure and can be repeated safely. A unique database key prevents duplicate submission. Cancellation and claiming are serialized.

SQLite suits a single-host demo; use PostgreSQL or a proper broker for larger workloads. The worker assumes short jobs, and does not renew leases automatically. The API has no tenant isolation, quotas or authentication. Do not expose it directly on the internet.

## Verification

```bash
python -m pytest -q
```

Tests cover HTTP validation, idempotency, concurrent claims and submissions, retries, stale leases, exhaustion, cancellation and queue counts. The previous market collector is preserved in the [legacy branch](https://github.com/Furasfast346/test_task/tree/archive/legacy-market-collector).

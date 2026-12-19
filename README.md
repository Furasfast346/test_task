# Durable Job Queue

[![CI](https://github.com/Furasfast346/test_task/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Furasfast346/test_task/actions/workflows/ci.yml)

A persistent background job service with a FastAPI endpoint, separate worker and browser dashboard. The example job aggregates integer monetary amounts; the interesting part is what happens when requests repeat or workers fail.

**Python · FastAPI · SQLite WAL · Docker Compose · pytest**

## Try it

```bash
docker compose up --build
```

Open [the dashboard](http://localhost:8000) or [Swagger](http://localhost:8000/docs). Submit a job, watch its state change, inspect the result and filter the queue.

```bash
curl -i -X POST http://localhost:8000/jobs \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: report-001' \
  -d '{"values_cents":[1200,3400,-500],"max_attempts":3}'
```

The first submission returns 202 and a Location header. Repeating the same key and payload returns the original job (200); changing the payload with the same key returns 409.

## Architecture

```mermaid
flowchart LR
    U[Client or dashboard] --> A[FastAPI]
    A --> Q[(Persistent queue)]
    W[Worker] -->|Atomic claim| Q
    W --> H[Job handler]
    H -->|Result or retry| Q
    Q --> A
```

The store rejects non-positive retry budgets and non-positive or non-finite lease durations before changing durable state. A short write transaction claims work and issues a lease token. Execution happens outside the transaction. A worker can commit its result only while it owns a valid lease; expired claims can be recovered. Handler errors trigger bounded exponential backoff.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | /jobs | Submit with idempotency key |
| GET | /jobs | Filtered, paginated job list |
| GET | /jobs/{id} | Status and result |
| POST | /jobs/{id}/cancel | Cancel queued work |
| GET | /stats | Counts by state |
| GET | /health | Database check |

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -q
```

Start `uvicorn app.main:app` and `python -m app.worker` in separate terminals. CI builds both containers and submits a real job to the worker, in addition to checking idempotency, concurrent claims, retries, stale leases and cancellation.

## Trade-offs

At-least-once execution, not exactly once: a crash may cause re-execution, so handlers must be safe to repeat. SQLite is suitable for a single-host demo; a larger deployment would use PostgreSQL or a broker. Leases are not renewed automatically; running jobs cannot be cancelled. Offset pagination may shift under concurrent writes. No authentication or tenant isolation; keep it local.

[Previous market collector (legacy branch)](https://github.com/Furasfast346/test_task/tree/archive/legacy-market-collector)

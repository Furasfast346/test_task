import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictInt

from .store import JobStore, KeyConflict, STATES


class JobInput(BaseModel):
    values_cents: list[Annotated[StrictInt, Field(ge=-10**12, le=10**12)]] = Field(min_length=1, max_length=10_000)
    max_attempts: int = Field(default=3, ge=1, le=5)


def create_app(store: JobStore | None = None):
    store = store or JobStore(os.getenv("JOB_DB", "runtime/jobs.sqlite3"))

    @asynccontextmanager
    async def lifespan(_app):
        store.initialize()
        yield

    app = FastAPI(title="Durable Job Queue", lifespan=lifespan)

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(Path(__file__).parent / "dashboard.html", media_type="text/html")

    @app.get("/jobs")
    def list_jobs(status: str | None = None, limit: int = Query(50, ge=1, le=100),
                  offset: int = Query(0, ge=0, le=10000)):
        if status is not None and status not in STATES:
            raise HTTPException(422, "Unknown job status")
        return store.list_jobs(status, limit, offset)

    @app.get("/health")
    def health():
        with store.connect() as db:
            db.execute("SELECT 1 FROM jobs LIMIT 1")
        return {"status": "ok"}

    @app.get("/stats")
    def stats():
        return store.stats()

    @app.post("/jobs", status_code=202)
    def submit(data: JobInput, response: Response,
               key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]):
        if not key.strip():
            raise HTTPException(422, "Blank idempotency key")
        try:
            job, created = store.submit(key, {"values_cents": data.values_cents}, data.max_attempts)
        except KeyConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        if not created:
            response.status_code = 200
        response.headers["Location"] = f'/jobs/{job["id"]}'
        return job

    @app.get("/jobs/{job_id}")
    def get(job_id: str):
        job = store.get(job_id)
        if job is None:
            raise HTTPException(404, "Job not found")
        return job

    @app.post("/jobs/{job_id}/cancel")
    def cancel(job_id: str):
        try:
            job = store.cancel(job_id)
        except KeyConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        if job is None:
            raise HTTPException(404, "Job not found")
        return job

    return app


app = create_app()

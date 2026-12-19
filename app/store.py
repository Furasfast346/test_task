"""Durable job storage. SQLite serializes short write transactions."""
import hashlib
import json
import math
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


STATES = ("queued", "running", "succeeded", "failed", "cancelled")


class KeyConflict(ValueError):
    pass


class JobStore:
    def __init__(self, path: str | Path):
        self.path = str(path)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()

    def initialize(self):
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, idem_key TEXT UNIQUE NOT NULL,
                    fingerprint TEXT NOT NULL, payload TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('queued','running','succeeded','failed','cancelled')),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL,
                    available_at REAL NOT NULL, lease_until REAL, lease_token TEXT,
                    result TEXT, error TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS jobs_ready ON jobs(status, available_at);
            """)

    @staticmethod
    def public(row):
        if row is None:
            return None
        data = dict(row)
        for field in ("idem_key", "fingerprint", "lease_token", "lease_until"):
            data.pop(field)
        for field in ("payload", "result"):
            if data[field] is not None:
                data[field] = json.loads(data[field])
        return data

    def submit(self, key: str, payload: dict, max_attempts: int = 3):
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer")
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        fingerprint = hashlib.sha256(f"{max_attempts}:{encoded}".encode()).hexdigest()
        now = time.time()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE idem_key=?", (key,)).fetchone()
            if row:
                if row["fingerprint"] != fingerprint:
                    raise KeyConflict("Idempotency key already used with a different request")
                return self.public(row), False
            job_id = uuid.uuid4().hex
            db.execute("""INSERT INTO jobs (id, idem_key, fingerprint, payload, status,
                max_attempts, available_at, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'queued', ?, ?, ?, ?)""",
                (job_id, key, fingerprint, encoded, max_attempts, now, now, now))
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            db.commit()
            return self.public(row), True

    def get(self, job_id: str):
        with self.connect() as db:
            return self.public(db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone())

    def list_jobs(self, status=None, limit=50, offset=0):
        with self.connect() as db:
            sql = "SELECT * FROM jobs"
            params = []
            if status is not None:
                sql += " WHERE status=?"
                params.append(status)
            sql += " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
            rows = db.execute(sql, (*params, limit, offset)).fetchall()
            return [self.public(row) for row in rows]

    def stats(self):
        with self.connect() as db:
            result = dict.fromkeys(STATES, 0)
            result.update(dict(db.execute("SELECT status,count(*) FROM jobs GROUP BY status").fetchall()))
            return result

    def cancel(self, job_id: str):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                return None
            if row["status"] not in ("queued", "cancelled"):
                raise KeyConflict("Only queued jobs can be cancelled")
            if row["status"] == "queued":
                db.execute("UPDATE jobs SET status='cancelled', error=NULL, updated_at=? WHERE id=?",
                           (time.time(), job_id))
                row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            db.commit()
            return self.public(row)

    def claim(self, lease_seconds: float = 30, *, now: float | None = None):
        if isinstance(lease_seconds, bool) or not math.isfinite(lease_seconds) or lease_seconds <= 0:
            raise ValueError("lease_seconds must be positive and finite")
        now = time.time() if now is None else now
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""UPDATE jobs SET status='failed', error='Worker lease expired',
                lease_until=NULL, lease_token=NULL, updated_at=?
                WHERE status='running' AND lease_until<=? AND attempts>=max_attempts""", (now, now))
            row = db.execute("""SELECT id FROM jobs WHERE attempts<max_attempts AND
                ((status='queued' AND available_at<=?) OR (status='running' AND lease_until<=?))
                ORDER BY available_at, created_at, id LIMIT 1""", (now, now)).fetchone()
            if row is None:
                db.commit()
                return None
            token = uuid.uuid4().hex
            db.execute("""UPDATE jobs SET status='running', attempts=attempts+1,
                lease_until=?, lease_token=?, updated_at=? WHERE id=?""",
                (now + lease_seconds, token, now, row["id"]))
            claimed = db.execute("SELECT * FROM jobs WHERE id=?", (row["id"],)).fetchone()
            db.commit()
            return self.public(claimed), token

    def finish(self, job_id: str, token: str, result: dict, *, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        with self.connect() as db:
            updated = db.execute("""UPDATE jobs SET status='succeeded', result=?, error=NULL,
                lease_until=NULL, lease_token=NULL, updated_at=?
                WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
                (json.dumps(result, allow_nan=False), now, job_id, token, now))
            return updated.rowcount == 1

    def fail(self, job_id: str, token: str, error: str, *, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT attempts,max_attempts FROM jobs WHERE id=?
                AND status='running' AND lease_token=? AND lease_until>?""",
                (job_id, token, now)).fetchone()
            if row is None:
                return False
            exhausted = row["attempts"] >= row["max_attempts"]
            delay = min(60, 2 ** (row["attempts"] - 1))
            db.execute("""UPDATE jobs SET status=?, error=?, available_at=?,
                lease_until=NULL, lease_token=NULL, updated_at=? WHERE id=?""",
                ("failed" if exhausted else "queued", error[:300], now + delay, now, job_id))
            db.commit()
            return True

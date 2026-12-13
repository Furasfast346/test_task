"""A separate process claims short, deterministic jobs and persists results."""
import logging
import os
import time

from .store import JobStore

logger = logging.getLogger(__name__)


def aggregate(payload):
    values = payload["values_cents"]
    return {"count": len(values), "sum_cents": sum(values),
            "min_cents": min(values), "max_cents": max(values)}


def run_one(store: JobStore, handler=aggregate):
    claim = store.claim()
    if claim is None:
        return False
    job, token = claim
    try:
        result = handler(job["payload"])
        if not store.finish(job["id"], token, result):
            logger.warning("Lost lease for %s", job["id"])
    except Exception:
        logger.exception("Job %s failed", job["id"])
        store.fail(job["id"], token, "Job execution failed")
    return True


def main():
    logging.basicConfig(level=logging.INFO)
    store = JobStore(os.getenv("JOB_DB", "runtime/jobs.sqlite3"))
    store.initialize()
    try:
        while True:
            if not run_one(store):
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

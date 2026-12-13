"""Exercise the running Compose API and worker without third-party dependencies."""
import json
import time
from urllib.request import Request, urlopen


def request(path, data=None, headers=None):
    body = json.dumps(data).encode() if data is not None else None
    with urlopen(Request("http://127.0.0.1:8000" + path, data=body,
                         headers={"Content-Type": "application/json", **(headers or {})}), timeout=5) as response:
        return json.load(response)


def main():
    job = request("/jobs", {"values_cents": [10, -5, 25]}, {"Idempotency-Key": "ci-smoke"})
    for _ in range(30):
        result = request("/jobs/" + job["id"])
        if result["status"] == "succeeded":
            assert result["result"]["sum_cents"] == 30
            assert request("/stats")["succeeded"] == 1
            print("API and worker smoke test passed")
            return
        if result["status"] == "failed":
            raise RuntimeError(result)
        time.sleep(1)
    raise RuntimeError("Worker did not finish the job")


if __name__ == "__main__":
    main()

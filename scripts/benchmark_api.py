"""Bounded local measurement using a disposable account and revocable ingestion key."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import secrets
import time
from uuid import uuid4
import httpx
import numpy as np


def main():
    base = "http://127.0.0.1:3000/api/v1"
    with httpx.Client(
        base_url=base,
        headers={"X-FlowGuard-Request": "console"},
        timeout=10,
        trust_env=False,
    ) as c:
        r = c.post(
            "/auth/register",
            json={
                "email": f"{uuid4()}@example.test",
                "password": secrets.token_urlsafe(24),
            },
        )
        r.raise_for_status()
        app = c.post("/applications", json={"name": "Local benchmark"}).json()["id"]
        key = c.post(f"/applications/{app}/api-keys").json()

        def batch(i):
            items = [
                dict(
                    eid=f"{i}.{j}",
                    ts=time.time(),
                    service="checkout",
                    name="queue.depth",
                    value=j,
                    unit="items",
                )
                for j in range(32)
            ]
            start = time.perf_counter()
            res = c.post(
                "/ingest/metrics",
                json=items,
                headers={"Authorization": "Bearer " + key["key"]},
            )
            res.raise_for_status()
            return ((time.perf_counter() - start) * 1000, res.json()["accepted"])

        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=4) as pool:
            samples = list(pool.map(batch, range(32)))
        elapsed = time.perf_counter() - start
        result = dict(
            batches=32,
            concurrency=4,
            events=sum(s[1] for s in samples),
            elapsed_seconds=elapsed,
            environment="loopback, one FastAPI process, PostgreSQL 16, 32 metrics per batch",
        )
        result.update(
            events_per_second=result["events"] / elapsed,
            p50_ms=float(np.median([s[0] for s in samples])),
            p95_ms=float(np.percentile([s[0] for s in samples], 95)),
        )
        c.delete(f"/applications/{app}/api-keys/{key['id']}").raise_for_status()
        print(json.dumps(result))
        Path("artifacts/api_benchmark.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )


if __name__ == "__main__":
    main()

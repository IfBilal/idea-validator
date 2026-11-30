"""Warm latency of M6 /search, run inside the kb pod (INTERNAL_TOKEN is in its environment).

    kubectl -n idea-validator exec -i deploy/kb -- python -c "$(cat scripts/measure_search_latency.py)" < queries.json

queries.json is a JSON list of query strings (the `query` fields of eval/retrieval/queries.yaml).
Prints one JSON line: calls, p50, p95 and max in milliseconds for hybrid and hybrid+rerank.
"""

import json
import os
import statistics
import sys
import time
import urllib.request

TOKEN = os.environ["INTERNAL_TOKEN"]


def search(query: str, rerank: bool) -> float:
    body = {
        "query": query,
        "k": 10,
        "filters": {},
        "mode": "hybrid",
        "rerank": rerank,
        "run_id": "run_latency0001",
    }
    request = urllib.request.Request(
        "http://localhost:8000/search",
        method="POST",
        headers={"X-Internal-Token": TOKEN, "Content-Type": "application/json"},
        data=json.dumps(body).encode(),
    )
    started = time.perf_counter()
    urllib.request.urlopen(request, timeout=120).read()  # noqa: S310 (the pod's own loopback)
    return (time.perf_counter() - started) * 1000


queries = json.loads(sys.stdin.read())
out = {}
for name, rerank in (("hybrid", False), ("hybrid_rerank", True)):
    search(queries[0], rerank)  # warm-up, not counted
    ms = sorted(search(q, rerank) for q in queries for _ in range(2))
    out[name] = {
        "calls": len(ms),
        "p50_ms": round(statistics.median(ms)),
        "p95_ms": round(ms[int(len(ms) * 0.95) - 1]),
        "max_ms": round(ms[-1]),
    }
print(json.dumps(out))

# kb (M6): Knowledge Base

Part of the Idea Validator system (docs/harness/03_ARCHITECTURE.md). One container per module.

| | |
|---|---|
| Module | M6 |
| Port | 8000 |
| Probes | `GET /health` (liveness), `GET /ready` (dependency checks), `GET /metrics` (Prometheus) |
| Owner | see `PROGRESS.md` / `services/README.md` |

## Layout
`src/svc_kb/`: `main.py` (app), `config.py` (settings), `api/` (routes only), `services/` (business logic),
`repositories/` (DB/Redis access), `clients/` (typed clients for other modules), `models/`.
Layering: `api -> services -> repositories/clients`; routes never touch the DB; services never import FastAPI.

## Config (environment / ConfigMap)
`LOG_LEVEL` (default INFO), `INTERNAL_TOKEN` (from a K8s Secret). Service-specific variables are added in `config.py`.
No hard-coded hosts: other modules are reached through `*_URL` environment variables.

`ONNX_THREADS` (optional): threads for the embedding and reranking models. Unset, it is the container's CPU quota
(cgroup v2 `cpu.max`, else v1 `cfs_quota_us`) capped by the CPU affinity (`svc_kb/services/cpus.py`). ONNX Runtime
otherwise starts one thread per host core, so a pod limited to 4 CPUs on a 20-core node was throttled: the 12-chunk
rerank took 509 ms with the default and 221 ms with 4 threads under a 4-CPU quota (same model, same scores).
Re-measure on the cluster with `scripts/measure_search_latency.py` after a deploy.

## Run and test
```bash
uv run --package idea-validator-kb uvicorn svc_kb.main:app --port 8000
uv run pytest services/kb
docker build -f services/kb/Dockerfile -t kb:$(git rev-parse --short=7 HEAD) .
```

# Operations manual and troubleshooting playbook

Companion to `HANDOVER.md` and `COMPLETION_PLAN.md`. Written 2026-12-05 by Claude Code for Bilal's session. Tags: **VERIFIED** (read from the repository in this session), **REPORTED**, **UNTESTED**, **ESTIMATE**.
Sources of truth: `scripts/gen_k8s.py` (services, call graph, jobs; the manifests under `k8s/` are generated from it and a drift test fails if they differ), `config/*.yaml`, `docs/harness/03_ARCHITECTURE.md`, `docs/harness/16_KUBERNETES.md`.

## 1. System reference

### 1.1 Services (namespace `idea-validator`; every container listens on **8000**, exposes `/health` and `/ready`, logs JSON lines; dev overlay forces 1 replica) **VERIFIED**
| Service | Module | Prod replicas in the generator | Secrets besides `INTERNAL_TOKEN` | Calls (NetworkPolicy edges derived from `CALLS`) | Notes |
|---|---|---|---|---|---|
| gateway | M1 | 2 | `JWT_SECRET` | profile, orchestrator, redis, critic | auth, REST/SSE; `REQUIRE_INPUT_RAIL=true` fails closed if the critic is unreachable; bcrypt logins pin a CPU |
| profile | M2 | 2 | `DATABASE_URL` | postgres, redis | users, profiles, saved ideas, history |
| orchestrator | M3 | 2 | `DATABASE_URL` | profile, kb, analyst, scouts, validators, verdict, critic, ideation, tools, postgres, redis | Validate and Discover graphs, budgets, approvals, admission limit (`config/budgets.yaml` b3) |
| scouts | M4 | 1 | `DATABASE_URL` | tools, postgres | public-source collection through M5 |
| tools | M5 | 2 | `GROQ_API_KEY`, `GEMINI_API_KEY`, `ZAI_API_KEY`, `OPENROUTER_API_KEY` | redis-tools | **the only service with internet egress**: `/fetch` and `/llm`; alias table in `config/llm.yaml`; allow-list in `config/sources.yaml`; token pacing 7.5k/min |
| kb | M6 | 2 | `DATABASE_URL`, `INGEST_TOKEN` | postgres, qdrant, redis | hybrid search (dense + BM25, RRF) and cross-encoder rerank of 12 candidates; three ONNX models baked into the image, CPU; limit 4 CPU / 2 Gi |
| analyst | M7 | 1 | none | kb | niches, trends, gaps; `GAP_MIN_PLATFORMS=1` (ADR-014) |
| ideation | M8 | 1 | none | tools, kb, analyst | `LLM_MODEL=hosted-default` (qwen's 1k tokens/min cap answers 429) |
| validators | M9 | 2 | none | scorer, kb, tools | `SCORER_TIMEOUT_S=240` |
| scorer | M10 | 1 | none | tools, llm-local | `MODEL_NAME`, `LOCAL_LLM_URL`, `LOCAL_MODEL_NAME`, `LOCAL_TIMEOUT_S`, `LLM_TIMEOUT_S=180` |
| verdict | M11 | 2 | none | none | pure engine; `config/verdict.yaml` m11@v2; no LLM, no network, no clock |
| critic | M12 | 1 | none | kb, tools | claim checks and input/claim rails; `LLM_JUDGE_MODEL=hosted-cheap` |
| agentops | M13 | 1 | `DATABASE_URL`, `ADMIN_TOKEN` | postgres | traces on a PVC (one writer, Recreate strategy), replay, drift, dashboard |
| ui | M1 UI | 1 | none | (browser only talks to the gateway) | React/Vite; served at `/` |
Datastores: `postgres:16.10-alpine`, `redis:7.4.6-alpine`, a second `redis-tools` (the internet-facing layer must not share keys), `qdrant:v1.15.5`, `llm-local` (llama.cpp server StatefulSet, 4 Gi PVC).
Ingress: `/api/(health|auth|profile|validate|discover|runs|ideas|versions|compare|history|events)...` -> gateway; `/` -> ui (`k8s/base/ingress*.yaml`).
Jobs/CronJobs: `migrate`, `migrate-kb`, `migrate-scouts`, `migrate-agentops` (own Alembic histories, recreated on every deploy), `seed` (manual, `make seed`), `eval`, CronJobs `ingest-raw` (**keep suspended**) and the drift report.

### 1.2 Configuration map (what a change means)
| File | Controls | Rule |
|---|---|---|
| `config/verdict.yaml` | weights (3 presets), `T_go 70`, `T_no 50`, floor 1.5, confidence (min 0.5), `min_scored 4`, `required_for_go` (all but learning), gates (min_sources 3, min_platforms 2), challenge and sensitivity steps | any change = bump `weights_version`/`thresholds_version`, run the harness, ADR, before/after matrices; **frozen** |
| `config/llm.yaml` (l15) | aliases, prices, tokens/min, fallback chains (Groq gpt-oss-120b -> qwen -> gemini-flash -> openrouter -> zai) | a retired model id turns every `/llm` call into a 502; the file is immutable once registered: bump the version |
| `config/budgets.yaml` (b3) | per-run caps (validate 60k tokens; discover 250k, 60 pages, 400 steps, $0.25; whatif 40k; challenge 10k; eval 80k), timeouts (`scorer: 240`, `llm: 90`), retries 2, **admission** (3 concurrent runs, 2 per user), `concurrency.scorers: 4` | over budget = stop or ask for approval |
| `config/sources.yaml` | egress allow-list and robots exemptions | every provider host must be here **and** an alias must exist, or startup fails |
| `config/prompts.yaml`, `prompts/`, `rubrics/` | versioned prompts and rubrics (scorer@v5 is current) | immutable once registered (`scripts/check_registry.py --update` registers new ones only) |
Cache keys include `profile_version`, `rubric_version`, `weights_version`, `engine_version`, `idea_version`: a verdict is never reused across versions.

### 1.3 How a Validate run flows (so you can point at the broken step)
`ui -> gateway (auth, input rail via critic) -> orchestrator` (admission check, budget ledger) `-> profile (facts) -> kb (evidence by the production query plan) -> analyst (features) -> validators -> scorer -> tools/llm (hosted alias chain)` per dimension `-> critic (claim check, relevance judge) -> verdict (M11, deterministic) -> gateway (card, SSE events) -> profile (saved version)`. Trace records for every step are written under one `run_id` (agentops). A card's `abstention_causes` and each score's `model` field say what actually happened.

## 2. Daily operations
```
export KUBECONFIG=/tmp/kc-iv     # or: kind get kubeconfig --name idea-validator > /tmp/kc-iv
kubectl -n idea-validator get deploy,sts,cronjob,job
kubectl -n idea-validator get pods -o wide | grep -v Running
kubectl -n idea-validator logs deploy/<svc> --tail=100
kubectl -n idea-validator top pods                 # metrics-server
curl -s http://127.0.0.1/api/health
make smoke ; make netpol-test ; make test-verdict
python3 scripts/gen_k8s.py --check                 # manifests == generator?
python3 scripts/check_registry.py                  # versions registered?
df -h / ; docker system df                         # disk is the usual killer
```
Quota state: `kubectl -n idea-validator exec deploy/tools -- python -c "import urllib.request as u;print(u.urlopen('http://localhost:8000/llm/availability').read().decode())"` (M5 `GET /llm/availability`, added in #348; may need the internal token header, see the code). One call through a named alias: `docs/handover/scratch/llm_proxy_call_check.py`.
Deploy discipline: **always from a clean checkout of main**; `scripts/deploy.sh <tag>` applies `config/` from your working tree. After it: `kubectl -n idea-validator patch cronjob ingest-raw -p '{"spec":{"suspend":true}}'` and re-apply any env you set by hand.

## 3. Troubleshooting playbook (symptom, cause, fix). Every row happened in this project.

### 3.1 Product and LLM behaviour
| Symptom | Cause | Fix |
|---|---|---|
| Card is `INSUFFICIENT_EVIDENCE` with "scorer error: RATE_LIMITED" or 429 in `tools` logs | free-tier quota (per-model daily token cap, 8k tokens/min, or Gemini daily cap) | check `/llm/availability`; wait for the 05:00 PKT reset; pin another alias; or a paid key (`.env`, `make secrets`, restart `tools`) |
| Harness row `error: other_model` | a fallback alias answered a dimension; the run is a mixed-model run | by design it is **excluded** from counts; pin one alias for the run (handover 7.2) |
| Every dimension abstains at `--concurrency` above 1 | scorers queue behind token pacing, time out ("scorers failed after retries"), the day's tokens are spent | `--concurrency 1`; one validation at a time on the free tier |
| "verdict not saved (422)" | services on **different image tags** (profile image drift) | deploy every service at one tag |
| Discover returns HTTP 429 or ends at 300k tokens | budget `discover.max_tokens 250000` plus quota; the run ends with a reason (#328) | smaller niche, more quota; do not raise the budget without an ADR |
| Discover "Open card" says "request failed validation" | reported on 2026-11-30 in `HANDOVER_FINAL.md` C.2: Discover ideas are not saved as ideas (not rechecked since; test it) | if still true: save them or link a read-only card |
| What-if version shows "No verdict yet" / 502 | fixed in #328; old test data only | re-run what-if |
| Judge or critic call times out the whole run | the judge shared the scorer's alias bucket | critic uses `hosted-cheap` (own bucket); keep it |
| Card says "no serious legal problem" when risk was never scored | fixed (#357): gate text now says risk was not assessed | n/a |
| A GO with weak quotes | absence claims accepted with any quote (known limit decided with Bilal) | hand read; label unconfirmed |
| Hosted answers 401 | an old (rotated) key is still in `app-secrets` | update `.env`, `make secrets`, `rollout restart deploy/tools` |
| Gemini 403, Mistral 402 | project without free tier / plan needs payment | do not wire them (decision on #285) |
| Z.ai answers 429 code 1302 | one parallel call allowed | `max_concurrency: 1` in `config/llm.yaml` (already set) |

### 3.2 Cluster and build
| Symptom | Cause | Fix |
|---|---|---|
| `tools` pods CrashLoop right after a deploy with a pydantic "List should have at most 3 items" | the **image is older than the config** (a fallback chain longer than the image allows); happened 2026-12-05 | deploy an image built from the same commit as the config; `kubectl set image` only with a matching build |
| `kubectl` answers from another cluster | `/usr/local/bin/kubectl` is k3s' binary and `KUBECONFIG` is unset | `export KUBECONFIG=...`; `scripts/lib/kube_guard.sh` refuses the wrong cluster |
| kind nodes do not boot | `fs.inotify.max_user_instances` is 128 | `sudo sysctl -w fs.inotify.max_user_instances=512` (persist in `/etc/sysctl.d/99-kind.conf`), or use the one-node config |
| Ingress refuses or wrong page | host port 80 taken; stale preview server on the same port | free the port (`fuser -k 80/tcp` only if it is yours); check which build you are looking at |
| `ImagePullBackOff` for any of our images | the tag was never pushed, or the registry is not on the kind network | `docker push localhost:5001/<svc>:<tag>`; `docker network connect kind kind-registry` |
| `llm-local` stuck in `ImagePullBackOff` on a fresh cluster | its image is `localhost:5001/llm-local:server`: nobody pushed it | `docker pull ghcr.io/ggml-org/llama.cpp:server && docker tag ghcr.io/ggml-org/llama.cpp:server localhost:5001/llm-local:server && docker push localhost:5001/llm-local:server` (tested 2026-12-06: it works; if `docker pull` times out, retry). Then load the model: `gh release download scorer-lora-v1-provisional -R IfBilal/idea-validator --pattern '*.gguf'` (986 MB, sha256 `b2ee8ee4...`) and `scripts/load_local_model.sh scorer-lora-v1.gguf`. The scorer answers with it first; one validation takes about 7 minutes on 10 CPUs, or scale it to 0; the deploy does not wait for it |
| Scoring takes 7-16 min on a laptop without a GPU | the fine-tuned scorer decodes on CPU | On a machine with an NVIDIA GPU (demo laptop: RTX 4050 6 GB, 16 GB RAM) run `scripts/gpu_llm_up.sh`: llama.cpp CUDA runs on the host with the same GGUF and `llm-local` forwards to it. The scorer still scores locally first and falls back to the hosted model exactly as before. Undo: `kubectl apply -f k8s/base/data/llm-local.yaml -f k8s/base/netpol/services.yaml && docker rm -f iv-llm-gpu`. Not yet run on a real GPU: see PR notes. |
| Builds or Jenkins fail oddly | **disk** (7.8 GB build cache, 66 GB volumes seen; below about 2 GB free nothing works) | `docker builder prune -af`, delete old worktrees; never prune volumes while the cluster runs |
| Jenkins run fails on all-digit tags | an all-digit short SHA was read as a number (#123, fixed) | use a SHA with a letter or the fixed script |
| `ingest-raw` added cards that are not in the snapshot | a deploy un-suspended it | suspend; compare count with 2,850; delete extras by `first_seen_at` in Postgres and Qdrant if needed (carefully) |
| Retrieval gate red after a corpus change | the baseline indexes the **committed snapshot**, not the live corpus; new data changes recall | `make test-retrieval`; re-baseline only with a human-reviewed change |
| Manifest/NetworkPolicy drift test red | someone edited `k8s/` by hand | edit `SERVICES`/`CALLS` in `scripts/gen_k8s.py`, run `python3 scripts/gen_k8s.py`, commit both |
| Registry check red | a registered prompt/rubric/config version changed in place | bump the version; `--update` only registers **new** ones; an unreleased version may be re-registered by deleting its line (done for `l15` on 2026-12-05 before release) |
| New egress needed from a service | NetworkPolicy is derived from `CALLS` | add the edge to the table; never open egress for another pod (hard rule 4) |
| `make test-retrieval` is slow | it indexes with the real models on CPU | several minutes is normal |

### 3.3 Git and CI
| Symptom | Cause | Fix |
|---|---|---|
| commitlint red | header over 100, a body line over 100, upper-case subject, merge-commit subject not conventional | cannot amend a pushed commit (no force-push): new branch from the diff, new PR, close the old one with a link |
| Approval vanished | every push dismisses approvals | re-approve after a sync; say so in the PR |
| A rebase lost a hand-resolved merge | rebase drops merge-commit content | merge `origin/main` into the branch instead |
| `ruff format` reflowed code and your scripted edit did not apply | formatter ran first | `grep` to confirm an edit landed before building on it |
| A subagent's finding looks alarming | 3 of 14 were overstated and 1 refuted | reproduce it yourself first |
| `gh` pushes as the wrong user | two accounts on the machine | `unset GH_TOKEN; gh auth switch -u IfBilal`; never print a token |

### 3.4 Evaluation harness
| Symptom | Cause | Fix |
|---|---|---|
| Rows fail after about an hour | the sign-in token expires after 3,600 s | the harness now signs in per idea; do not reuse an old token |
| A run stopped on a quota | free tier | rerun the same command: rows append to `<out>.rows.jsonl` and it resumes |
| Numbers differ between two runs | the sample is 26 ideas; run-to-run differences mix several changes | report ranges, never a rate from 2-3 runs |
| Someone proposes to tune on the labelled set | forbidden (hard rule) | the dev set `eval/dev/ideas.jsonl` is for fixes; the 74 labelled ideas are for the tuning run only |

## 4. Local development without the cluster
`make up` (Postgres, Redis, Qdrant on 127.0.0.1 via compose) and `make migrate`; unit, component and behaviour tests: `make test`; one service: `uv run pytest services/<svc>/tests -q`; UI: `cd services/ui && npm test` (314 tests passed on 2026-12-05); verdict engine and 27 golden vectors: `make test-verdict`; lint and types: `make lint && make typecheck`.
A **fresh-clone** check from a throw-away clone: `scripts/fresh_clone_check.sh [SOURCE] [REF]` (the last recorded run is `docs/report/evidence/final/outputs/fresh-clone-pr330-branch.txt`).

## 5. CI and CD at a glance
GitHub Actions `pr-checks.yml`: commitlint, lint-type, unit-tests, integration-tests, retrieval-gate (runs only when retrieval inputs changed), contracts, docker build per service, ui-tests, docker-ui, manifests (kubeconform), registry, security. Jenkins (`Jenkinsfile`): Checkout, Build (`make images`), Push, Deploy (`scripts/deploy.sh`), Smoke, and an Eval stage that is **off** unless `EVAL_NIGHTLY=true`; it polls a **local** branch on Taimoor's machine, not main.

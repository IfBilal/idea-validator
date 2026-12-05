# Idea Generator with Go / No-Go

CS4032 Software Construction and Development, FAST-NUCES. Semester project by a group of 2.

An interactive multi-agent system that helps a student choose a project. It collects startup ideas and products from
public sources (Hacker News, GitHub, Stack Exchange; Reddit and Product Hunt are credential-gated and off by policy),
organises them into a knowledge base of "cards", and works in two modes:
- **Discover**: give your profile, get ideas that fit, including new ideas built from gaps in the data.
- **Validate**: bring an idea and get **GO / PIVOT / NO-GO / INSUFFICIENT EVIDENCE** with evidence quotes, what would change
  the verdict, and how stable it is.

> The language model never decides the verdict. Models produce evidence-backed scores; a deterministic, unit-tested
> engine (M11, `services/verdict`) turns them into the verdict. Decision support, not a prediction of success.

![architecture](docs/harness/figure1_architecture_from_pdf.png)

## Architecture in one list
14 Deployments on Kubernetes (kind), one container per module, behind an ingress at `http://127.0.0.1`:
- **UI** (`services/ui`, React) talks only to the **gateway** (`services/gateway`, M1), which handles auth and the REST/SSE API.
- **profile** (M2): users, profiles, saved ideas, history (Postgres, Redis cache).
- **orchestrator** (M3): the Validate and Discover graphs, budgets, approvals.
- **scouts** (M4) and the **ingestion** job collect public data; **tools** (M5) is the only service allowed to reach the internet (NetworkPolicy), including all LLM calls.
- **kb** (M6): cards, hybrid retrieval and rerank (Postgres + Qdrant).
- **analyst** (M7), **ideation** (M8), **validators/scorer** (M9, M10): niches, new ideas, six scored dimensions with quotes.
- **verdict** (M11): the deterministic engine. **critic** (M12): checks every claim against its quote, injection rails.
- **agentops** (M13): traces, replay, drift, dashboard; the evaluation job lives in `jobs/evaluation`.

## Prerequisites
| Tool | Version | Used for |
|---|---|---|
| Python + [uv](https://docs.astral.sh/uv/) | 3.12 | services, libs, tests |
| Node.js + npm | 20 LTS or newer | React UI (`services/ui`) |
| Docker | recent | images, `docker compose`, test containers |
| kind, kubectl, kustomize | recent | the local Kubernetes cluster |
| git + GitHub CLI (`gh`) | recent | PR workflow (optional to run the system) |
| RAM | 16 GB or more | cluster, databases, services |

## Keys and `.env`
`cp .env.example .env` (git-ignored, never commit it). `make up` / `make dev-env` fill the missing random secrets
(`POSTGRES_PASSWORD`, `JWT_SECRET`, `INTERNAL_TOKEN`, `INGEST_TOKEN`, database URLs) for you.
Keys you add yourself:
- **Needed for real model answers:** at least one LLM key, normally `GROQ_API_KEY` (primary, free tier). `ZAI_API_KEY` and `GEMINI_API_KEY` are optional fallbacks; the aliases are in `config/llm.yaml`.
- **Optional:** `GITHUB_TOKEN` (higher GitHub rate limit for the scouts). `REDDIT_*` and `PRODUCTHUNT_TOKEN` are not used (sources are off).
- **Not needed to run tests or the verdict engine:** no key at all.
`make secrets` (called by `make deploy`) copies `.env` into the cluster Secret.

## From a clean clone
Tests and lint, no cluster, no keys:
```bash
git clone https://github.com/IfBilal/idea-validator.git && cd idea-validator
make setup          # uv sync --all-packages, pre-commit hooks, npm ci for the UI
make lint           # ruff, import layering, eslint
make typecheck      # mypy, tsc
make test           # unit, component and behaviour tests (Python and UI); integration cases need Docker
make test-verdict   # the verdict engine and its golden vectors
```
`scripts/fresh_clone_check.sh [SOURCE] [REF]` automates this from a throw-away clone. `make help` lists every target.

Dev databases on the host (Postgres, Redis, Qdrant via compose, bound to 127.0.0.1):
```bash
make up        # creates missing secrets in .env, starts the stack, waits until healthy
make migrate   # Alembic migrations on that Postgres
make down      # stop; volumes are kept (`docker compose down -v` deletes the data)
```
If a host port is taken set `POSTGRES_PORT`, `REDIS_PORT` or `QDRANT_PORT` in `.env`.

## Run the whole system on a local cluster
```bash
cp .env.example .env            # then add GROQ_API_KEY (see above)
make k8s-up                     # kind + Calico + local registry + ingress + metrics-server (scripts/k8s_up.sh)
make images TAG=dev             # build and push the module images to localhost:5001
make deploy TAG=dev             # secrets from .env, manifests, datastores, migrate Job, all Deployments (scripts/deploy.sh)
make seed                       # restore the newest card snapshot from data/snapshots/ into the KB
```
The policy pages (risk evidence, 14 cards, ADR-017) are not in the snapshot restore. After `make seed` on a fresh cluster run, once:
```
INGEST=$(kubectl -n idea-validator get secret app-secrets -o jsonpath='{.data.INGEST_TOKEN}' | base64 -d)
kubectl -n idea-validator exec -i deploy/orchestrator -- sh -c 'cat > /tmp/policy_cards.json' < data/policy/policy_cards.json
kubectl -n idea-validator exec -i deploy/orchestrator -- env INGEST_TOKEN="$INGEST" POLICY_CARDS=/tmp/policy_cards.json python - < scripts/ingest_policy.py
```
Without them every idea abstains on risk (no valid GO). The Jenkins pipeline does not run this step yet.
```
make smoke                      # register, login, save a profile, read it back, through the ingress
make netpol-test                # only the tool layer reaches the internet; the rest stays closed
```
Open the UI at **http://127.0.0.1/** (the ingress; the API is under `/api`). Register an account, save a profile, then
use **Validate** or **Discover**. Cluster scripts use their own kubeconfig (`~/.kube/idea-validator.kubeconfig`) and refuse any other context.
`make k8s-verify` proves registry, ingress, metrics and NetworkPolicy enforcement. `make jenkins` starts Jenkins on 127.0.0.1:8085 (`Jenkinsfile`, `docs/jenkins.md`); GitHub Actions (`.github/workflows/pr-checks.yml`) runs the PR checks.

## What to expect
- A Validate run takes minutes, not seconds, and costs 10 to 20k model tokens. Free-tier quotas allow only a few validations a day; when a model is throttled its dimensions abstain and the card says so.
- Many ideas end as INSUFFICIENT EVIDENCE or NO-GO when the knowledge base has no citable evidence for a dimension. This is by design: the system abstains instead of guessing.
- The knowledge base is developer-centric (GitHub, Hacker News, Stack Exchange), so ideas outside software have thin evidence.

## Tests and evaluation
- `make test`, `make test-verdict`, `make test-retrieval` (indexes the snapshot with real models, several minutes), `uv run pytest libs/common/tests -q` (repo hygiene, manifests, traceability generator).
- `make eval` runs the evaluation Job on the cluster and gates on `eval/results/baseline.json`; it exits 2 without `eval/labelled/labelled_set.jsonl`. `make eval-gate` compares the newest saved result without a cluster run. `make tune` proposes thresholds from a result (offline; it refuses AI labels).
- `make replay RUN=<run_id>` replays a stored run through the verdict engine and checks it reproduces the verdict.

## Repository layout
| Path | What |
|---|---|
| `services/` | one folder per module (gateway, profile, orchestrator, scouts, tools, kb, analyst, ideation, validators, scorer, verdict, critic, agentops, ui) |
| `libs/common/` | shared library and the repo-wide tests |
| `jobs/` | ingestion, evaluation, fine-tuning jobs |
| `config/`, `rubrics/`, `prompts/`, `schemas/` | thresholds, weights, model aliases, rubrics, versioned prompts, JSON contracts |
| `k8s/` | Kustomize manifests (generated by `make k8s-gen`; a test fails on drift) |
| `eval/`, `data/` | labelled sets, golden vectors, results; card snapshots |
| `scripts/` | cluster, deploy, eval and measurement scripts (see `scripts/README.md`) |
| `docs/` | see below |

## Where the docs are
- `docs/report/REPORT.md` (and `REPORT.pdf`, 10 pages): the final report; `docs/report/MARKS_TABLE.md`: honest status per requirement group.
- `docs/harness/00_INDEX.md`: the specs (requirements, architecture, verdict engine, testing, CI/CD, Kubernetes); `26_REQUIREMENTS_TRACEABILITY_MATRIX.md`: requirement to test to evidence.
- `docs/source/`: the instructor's PDFs (`Project.pdf`, `Project_Guide.pdf`).
- `PROGRESS.md`: current state and open work. `docs/HANDOVER_FINAL.md`: latest handover (the older `docs/HANDOFF_2026-11-29.md` is history).
- `docs/decisions/` (ADRs), `docs/ai-usage-log.md`, `docs/contribution.md`, `docs/FRESH_CLONE_TEST.md`, `docs/screenshots/`.
- `CLAUDE.md` is the rules file for coding agents (`AGENTS.md` is a copy of it); `main` is protected: work on a branch and open a PR.

## Honest limits
- The system runs end to end, but on main no run has yet produced a GO or a PIVOT on live data; the evidence is in `PROGRESS.md`.
- The fine-tuned scorer is a pipeline demonstration trained on AI-teacher labels, not the live scorer. The labelled verdict set has one human labeller; the second is an AI.
- Retrieval labels are AI-assisted. Free-tier model quotas, not the code, limit how many validations run per day.

## Team
| Member | Roll no. | Role |
|---|---|---|
| Taimoor (`T361`) | 24i-3015 | Dev A: Platform, Data, Ops & UI |
| Bilal (`IfBilal`) | 24i-3166 | Dev B: Decision, Agents & Analysis |

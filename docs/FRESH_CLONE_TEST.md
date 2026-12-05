# Fresh-clone start test (P11-T06)

Goal: someone who has never seen the repo starts it in at most 10 commands. Run it on a second laptop and record the date and result at the bottom.

Note: the commands below match the Makefile as of 2026-12-05 (`make help`).

Prerequisites: git, Python 3.12 via uv, Docker (or Podman) for databases and tests, Node 20+ only once `services/ui` exists. For the cluster part: kind, kubectl, kustomize and about 16 GB RAM (see `README.md`).

## A. Without a cluster (no credentials)

```bash
git clone https://github.com/IfBilal/idea-validator.git && cd idea-validator   # 1
make setup          # 2  uv sync --all-packages + pre-commit
make lint           # 3
make typecheck      # 4
make test           # 5  integration cases need Docker (testcontainers) or TEST_REDIS_URL / TEST_DATABASE_URL; they are skipped with -m "not integration"
make test-verdict   # 6
make up             # 7  Postgres, Redis, Qdrant via compose; creates a git-ignored .env
make migrate        # 8
make down           # 9
```

Automated version of A (clones to a temp dir, fails loudly, prints what it skipped): `scripts/fresh_clone_check.sh [SOURCE] [REF]`.

## B. On Kubernetes (needs a local `.env`; an LLM key only for real model calls)

```bash
cp .env.example .env && make k8s-up && make images TAG=dev && make deploy TAG=dev && make smoke && make netpol-test
```

`make seed` (needs the card snapshot in `data/snapshots/`), `make eval` (needs `eval/labelled/labelled_set.jsonl`) and `make replay RUN=<id>` (needs a stored run) have their own prerequisites; see `README.md`.

## Result log

| Date | Machine / OS | Section | Result | Fixes made |
|---|---|---|---|---|
| 2026-11-27 | author's laptop, no Docker | A (script) | stopped at unit tests: the real-Redis budget cases needed Docker | marked them `integration` (PR #63) |
| 2026-11-30 | Bilal's laptop (Fedora Linux 7.3, uv 0.13.9, Podman with Postgres and Redis for the tests) | A (`scripts/fresh_clone_check.sh`, local clone of branch `docs/report-final` at 920964b, `UV_OFFLINE=1` from the warm dependency cache) | **passed**: clone, sync, lint, typecheck, unit tests, verdict tests (golden vectors), schema drift, generated manifests up to date, `make dev-env`. Skipped, and reported as skipped by the script: compose config (no compose provider) and kustomize, kubeconform, kube-linter (no kubectl here) | none needed |
| 2026-11-30 | Bilal's laptop (Fedora Linux 7.3, uv 0.13.9, Podman with Postgres and Redis for the tests) | A, from the GitHub URL (`scripts/fresh_clone_check.sh https://github.com/IfBilal/idea-validator.git main`, a real clone, nothing local) | **passed**: clone, sync, lint, typecheck, unit tests, verdict tests (golden vectors), schema drift, generated manifests up to date, `make dev-env`. Skipped and reported as skipped: compose config and kustomize/kubeconform/kube-linter (not installed on this machine) | none needed |
| 2026-11-30 | Bilal's laptop (same machine as the rows above; Fedora Linux 7.3, uv, Podman) | A, from the GitHub URL on `main` at 9ddcabd (`scripts/fresh_clone_check.sh https://github.com/IfBilal/idea-validator.git main`) | exit 0: clone, sync, lint, mypy, unit tests, verdict tests, schema drift, generated manifests, dev `.env`; SKIPPED compose config, kustomize, kubeconform, kube-linter (tools missing) | none needed |

**Not run (stated 2026-12-05):**
- Section B (Kubernetes from a clean machine): no row above covers it, so it is not proven as a clean-clone walkthrough. The cluster was built and deployed step by step by the author (smoke and netpol outputs are in the proof folder, `docs/report/evidence/final/` on branch `docs/final-evidence`), which is not the same test.
- A clone of `main` after the latest merges (#325 to #330) and the README-only walkthrough (following only the rewritten `README.md`): not run. The last recorded run on `main` is 9ddcabd (2026-11-30). A run of the PR #330 branch (clone, sync, lint, typecheck, unit tests, verdict tests, schema drift, k8s generation, compose config, kustomize, kubeconform; kube-linter skipped) is recorded in that proof folder only, not in this table.
- Section A steps 7 to 9 (`make up`, `make migrate`, `make down`): the script does not run them, so no row above shows them run on a clean clone.


## Second machine (2026-12-03)

Not proven here: the independent run on another machine is reported done by Taimoor on 2026-12-03 (his statement, accepted by Bilal; no log or receipt is stored in the repository). A log from that machine would belong here if one is ever added.

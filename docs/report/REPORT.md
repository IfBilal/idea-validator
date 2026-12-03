# Idea Generator with Go / No-Go: project report

CS4032 Software Construction and Development, FAST-NUCES. Group of 2: Taimoor (24i-3015, `T361`) and Bilal (24i-3166, `IfBilal`). Repository: https://github.com/IfBilal/idea-validator

> Reading guide. Every statement is backed by a file, a test or a committed result named next to it. Figures that came from a proxy (an AI teacher instead of the production scorer) or from an AI labeller are labelled PROXY or AI in plain words. Screenshots are in `docs/screenshots/` and are not counted in the page limit.

## 1. Summary and changes from the architecture

We built a Discover / Validate system for students choosing a project. Discover proposes ideas from a profile and from gaps in the data. Validate takes an idea and returns `GO`, `PIVOT`, `NO-GO` or `INSUFFICIENT_EVIDENCE` with evidence, what would change it, and stability (`STABLE` / `BORDERLINE`). Each module is its own container in namespace `idea-validator`.

The rule everything is built around: **the language model never outputs or adjusts the verdict.** Models produce evidence-backed scores. The Verdict Engine (M11) is plain Python (no LLM, network, randomness or clock) and turns scores into the verdict (`docs/decisions/ADR-001-verdict-from-code.md`).

| Change from Figure 1 | Why | Where |
|---|---|---|
| Hosted-LLM calls go through M5 `/llm/v1/chat/completions` | "Only M5 reaches the internet" stays literally true; one place for keys, allow-list, cost | `docs/decisions/ADR-003-llm-calls-through-m5.md` |
| The M5 proxy is a thin OpenAI-compatible adapter, not the LiteLLM SDK (LiteLLM stays pluggable behind `Poster`) | Same SSRF guard and pinned address as `/fetch`; small image; exact offline-testable cost | `docs/decisions/ADR-008-llm-proxy-adapter.md` |
| Learning is scored by the Feasibility-for-this-student scorer (own rubric `learning@v1`) | Description names 4 scorers and 6 dimensions; both depend on the profile | `docs/decisions/ADR-004-learning-dimension-scorer.md` |
| Score = blend of computed-feature prior and model judgment (alpha 0.6, rounded to 0.5) | Description 5.1 asks for features plus judgment | `docs/decisions/ADR-006-score-blend.md`, `config/verdict.yaml` |
| M2 is a separate service from the M1 gateway | Layered backend as in Assignment 1 | `services/profile/`, `services/gateway/` |
| Third source is keyless; Reddit and Product Hunt optional | Approval/token cannot be scheduled; scraping or logging in is forbidden | `docs/decisions/ADR-009-third-keyless-data-source.md`, `docs/data-sources.md` |
| Fine-tuning uses transformers + PEFT (QLoRA on a local 8 GB GPU for the Phase A smoke run; the real run is a free Kaggle GPU kernel, `idea-validator-finetune`), not Unsloth on Colab | Same QLoRA method and hyperparameters; no data upload | `docs/decisions/ADR-010-finetune-on-local-8gb-gpu.md` |
| M7 clusters by deterministic agglomeration on TF-IDF, not HDBSCAN on embeddings (first slice) | Run on the 1,387-card snapshot: 94 niches (47 rising, 47 flat, 0 saturated), 39 cards unassigned; deterministic, no embedding model needed | `docs/decisions/ADR-011-analyst-clustering.md` |

Work split (`PROGRESS.md`): Dev A (Taimoor) owns M14, M5, M4, M6i, M6, the UI, M10t, M10 serving and M13 operations. Dev B (Bilal) owns M11, M2, the M1 gateway, M3, M9, M8, M7, M12 and M13 evaluation.

## 2. Modules and architecture

![Deployed architecture: 14 services, their datastores and every allowed call; only M5 reaches the internet](architecture.svg)

*Figure 1. Our own architecture, drawn by `scripts/gen_architecture_diagram.py` from the same call table that generates the NetworkPolicies (`scripts/gen_k8s.py`), so it cannot drift from what is deployed.*

| Module | Directory | Responsibility (what exists) |
|---|---|---|
| M1 Gateway | `services/gateway` | Only API entrance: register/login (JWT), `/profile`, `/validate`, `/discover`, `/runs/{id}` (+ `/answer`, `/approve`, SSE `/events`), `/ideas`, versions, `/compare`, `/challenge`, `/whatif`; Redis rate limits, security headers, 32 KiB body limit |
| M1 UI | `services/ui` | React 19 + TypeScript + Vite, Tailwind, TanStack Router/Query, zod: sign-in, profile, Validate with a live run panel (SSE), questions and approvals, the verdict card (including the no-verdict and insufficient-evidence variants), challenge and what-if, Discover, history and compare, run trace viewer. The browser talks only to M1; responses are validated and fail closed; the UI never computes or edits a verdict. Served by nginx-unprivileged with a runtime `config.js`. |
| M2 Profile, Session, Cache | `services/profile` | Postgres + Alembic (users, profiles, ideas, versions, verdicts, runs, approvals); argon2id; Redis verdict cache with versioned keys (`libs/common/src/common/cache_keys.py`) |
| M3 Orchestrator | `services/orchestrator` | LangGraph state machines: Validate, Discover (debate capped at 3 rounds), challenge, what-if; parallel scorers, retries/timeouts, atomic Redis budget ledger, approvals and questions as interrupts, Postgres checkpointer |
| M4 Scouts | `services/scouts` | Hacker News, GitHub, Stack Exchange (keyless; Lobsters and credential-gated sources are off) through M5 only, resumable cursors, circuit breaker, advisory-lock single flight, CronJobs per source; items land in `scouts.raw_pages`. |
| M5 Tool Layer | `services/tools` | Only internet exit: `/fetch` (URL policy, robots.txt, per-domain rate limits, cache, sanitiser) and the `/llm` proxy with per-run cost accounting |
| M6 Knowledge Base | `services/kb` | Card store, chunking that keeps `card_id`, hybrid search (dense + BM25, RRF) with rerank, quotes, HTTP API |
| M6i Ingestion | `jobs/ingestion` | Raw items to cards: canonical URLs, per-source mapping, e-mail and handle masking, exact and MinHash near-duplicate removal (platforms kept for the evidence gate), batched posts to M6, snapshot and restore (`make seed`). |
| M7 Analyst | `services/analyst` | Deterministic niches, monthly series, rising/flat/saturated, gaps, features |
| M8 Idea Generator | `services/ideation` | Ideator, Gap Analyst, Skeptic, Change Suggester, Idea Rewriter; code-enforced rules (known gap, real evidence ids, effort vs hours, similarity to existing products) |
| M9 Validation | `services/validators` | Four parallel scorers, one rubric each (`rubrics/*@v1.yaml`), feature prior + model blend, abstain without valid evidence |
| M10 Scoring Model | `services/scorer` | Prompt builder, reply validation, hosted fallback through M5; the llama.cpp serving wrapper is built, the GGUF export and CPU benchmark of the fine-tuned model were not run (section 5) |
| M10t Fine-tuning | `jobs/finetune` | Candidates, draft labels, review CLI, split by idea, QLoRA train, export, compare, benchmark |
| M11 Verdict Engine | `services/verdict` | Gates, weights, thresholds, confidence, challenge, sensitivity, what-if; rules in `config/verdict.yaml` |
| M12 Critic | `services/critic` | Claim check, competitor-name check against the KB, input rail, approval evaluation, objection filtering |
| M13 AgenticOps | `services/agentops`, `jobs/evaluation` | Evaluation harness, metrics, tuning grid, regression gate and tuning cases in `jobs/evaluation`; trace store, prompt and rubric registry, drift report and dashboard in `services/agentops` |
| M14 Platform | `.github/workflows/pr-checks.yml`, `Jenkinsfile`, `k8s/`, `scripts/` | CI, delivery, Kubernetes |

Stack (`CLAUDE.md` section 6, `docs/harness/29_TECH_STACK.md`): Python 3.12 + uv, FastAPI + Pydantic v2, httpx, structlog JSON logs, PostgreSQL 16 + SQLAlchemy async + Alembic, Redis 7, Qdrant, LangGraph (ADR-007), PydanticAI, Qwen2.5-1.5B-Instruct + QLoRA, kind + Calico + ingress-nginx, Kustomize, GitHub Actions, Jenkins. Every service exposes `/health`, `/ready`, `/metrics`.

## 3. Verdict design

**Gates, in order** (`config/verdict.yaml`): Evidence (at least 3 sources on at least 2 platforms, else `INSUFFICIENT_EVIDENCE`); Feasibility (effort fits hours, else `NO-GO` with the hours gap); Risk (no legal/safety blocker, else `NO-GO` naming it); Duplicate (no same-user clone unless Differentiation >= 3, else `NO-GO` naming the product).

**Weights** (sum 100; description presets, unchanged so far): startup 25/20/20/15/15/5, portfolio 15/15/15/25/10/20, course project 10/10/15/35/10/20 over demand_pain, competition, differentiation, feasibility, risk, learning. No weight was changed: the proxy tuning run proposed none and its threshold proposal was not applied (ADR-013).

**Thresholds**: `T_go 70`, `T_no 50`, floor `1.5` on the first five dimensions only. Score in [50,70) or a floor breach gives `PIVOT` naming the weakest dimension. **Confidence** = `0.7 x mean(dim confidence) + 0.3 x min(1, sources/5)`; below 0.5 gives `INSUFFICIENT_EVIDENCE`. **Challenge**: each accepted objection gives score -0.5 (max -1.0 per dimension) and confidence -0.1. **Sensitivity**: each weight +/-20% plus the least-confident score +/-1, 14 runs; any flip gives `BORDERLINE`. **What would make this GO**: the smallest change that changes the verdict (step 0.5, at most 3 candidates); applying it re-runs scorers and engine and stores a new version.

**Rubrics.** One versioned file per dimension, `rubrics/<dimension>@v1.yaml`. Excerpt of `rubrics/competition@v1.yaml` (`@v2` adds a worked example per level, see `docs/rubrics.md`):

```yaml
dimension: competition
anchors:
  5: "No direct competitor in the KB for this user and core features; niche rising."
  3: "Several competitors but none dominant; clear room in a segment."
  0: "Dominated by large incumbents with the same core features for the same user."
features: [n_competitors, competitor_strength, niche_saturation]
feature_prior:   # deterministic, blended with the model score (alpha 0.6)
  - { when: "n_competitors == 0 and niche_saturation == 0", score: 5 }
  - { when: "n_competitors <= 5 and niche_saturation < 1", score: 3 }
evidence_rule: "Every score cites evidence ids from the provided EVIDENCE block. No valid evidence -> abstain."
```

**Why a model cannot decide.** (1) Scorer/critic/ideation output parsers discard unknown keys such as `verdict` and `decision`. (2) M11 is tested for purity and determinism (`services/verdict/tests/unit/test_purity_and_determinism.py`). (3) Rules live in a ConfigMap-mounted file with `engine_version`, `weights_version`, `thresholds_version`, `rubric_set`. (4) Every cache key includes `profile_version`, `rubric_version`, `weights_version`, `engine_version`, `idea_version` (`libs/common/src/common/cache_keys.py`, `libs/common/tests/test_cache_keys.py`).

**Evidence or abstain.** Scores carry `evidence_ids` that exist in M6; a scorer without valid evidence returns `score: null`, `confidence: 0` (`services/validators/tests/unit/test_validators_runner.py`). M12 rejects competitor names that are not KB cards. M8 drops ideas that cite unknown gaps or invented evidence ids (`services/ideation/tests/unit/test_ideation_rules.py`).

**Tests.** 24 golden vectors cover every gate, threshold edge, floor rule, challenge cap, sensitivity flip and what-if (`eval/verdict/test_vectors.json`, reference `eval/verdict/reference_engine.py`, production check `services/verdict/tests/unit/test_golden_vectors.py`). The verdict engine has 121 tests and 99 percent line coverage (550 statements, 6 missed; `uv run pytest services/verdict --cov=svc_verdict`, measured 2026-11-30).

**Worked example** (the description's portfolio example, reproduced as golden vectors): scores 3.5/2.0/3.0/4.0/3.5/4.5, weights 15/15/15/25/10/20, all gates pass. Weighted score 70.5, no floor breach, so `GO`. Feasibility weight -20% gives about 69.9, so the card reads `GO, BORDERLINE`. **A real run** (a card stored by the live system, kept as `jobs/evaluation/tests/fixtures/live_card_pivot.json`): verdict `PIVOT`, score 53.0, confidence 0.58, stability `STABLE` (14 sensitivity runs, 0 flips), all four gates pass (evidence 15 sources on 3 platforms), weakest dimension feasibility. Six scores, each citing cards of the knowledge base: demand 3.0, competition 3.5, differentiation 3.0, feasibility 2.0, risk 4.5, learning 2.0, with confidences 0.27 to 0.53 and evidence such as `card_7c4031b6#c0` and `card_aa52c6c7#c0`. What would make it GO: raise feasibility from 2.0 to 4.5 (score 70.5, but not stable). Screenshot 14 (`docs/screenshots/14-ui-verdict-card.png`) shows a verdict card in the UI.

**Tuning, before and after.** Tooling exists: `jobs/evaluation/src/evaluation/metrics.py` (agreement, kappa, confusion matrix, false-GO), `tuning.py` (bounded grid over thresholds and weights with k-fold; never edits `config/verdict.yaml`), `gate.py` (regression gate). The labelled set (`eval/labelled/labelled_set.jsonl`) has 74 items: Bilal's human labels decide every verdict (10 clear GO, 36 clear NO-GO, 16 borderline, 12 thin evidence); the second column is Taimoor's, labelled for him by Claude Code (an AI, blind) at his instruction, so this is a human-plus-AI set, not two humans (`eval/labelled/LABELLING_RECORD.md`).

| | Before (`t1`, `w1`) | After |
|---|---|---|
| Hand-labelled items | 74 (human labels by Bilal; second labeller is a blind AI, 33 agree and 41 differ, human label decides) | same |
| Agreement / kappa (PROXY run, see below) | 0.297 (22 of 74) / 0.139 | 0.324 (24 of 74) / 0.151, on the same 74 items (in-sample) |
| False-GO count (system GO, human NO-GO) | 4 | 0 (held-out cross-validation: 4 to 0 too) |
| 4x4 confusion matrix (rows human GO, PIVOT, NO-GO, INSUFFICIENT; columns system in the same order) | `[[1,4,0,5],[2,8,0,6],[4,10,2,20],[1,0,0,11]]` | `[[0,5,0,5],[0,9,1,6],[0,12,4,20],[0,1,0,11]]` |
| Thresholds | `T_go 70, T_no 50, floor 1.5` (`t1`, `w1`) | proposed `T_go 80, T_no 55, floor 1.5` (`t2`); weights unchanged in the proposal (`w2` label only) |

**These numbers are a PROXY, not the full-system run of `docs/TUNING_RUNBOOK.md`.** The six dimension scores come from a 7B teacher model (Qwen2.5-7B-Instruct, Kaggle kernel, `teacher_labels.jsonl`) reading BM25-selected evidence, not from the hosted scorer reading the production retrieval; the gate inputs (evidence count and platforms) come from the real hybrid+rerank retrieval over the snapshot (top 10 cards; 73 of 74 ideas pass the evidence gate); effort comes from the labelled item. Built by `scripts/proxy_tuning_cases.py`; inputs and outputs are `eval/results/proxy-teacher-2026-11-29.{cases.jsonl,tune.json}` and `proxy-kb-counts-2026-11-29.json`. The verdict labels are Bilal's human labels (the second labeller is an AI, see above), the scores are an AI teacher's. The tuner's recommendation was `apply` (held-out cost 70.0 to 52.0, gain 26 percent, false GO 4 to 0), and it was **not applied to `config/verdict.yaml`**: thresholds tuned on a proxy scorer must be confirmed by a run of the real system (GPU laptop or a paid key) before a new weights version and ADR. What the proxy does show: with these scores the engine is too lenient on GO (4 false GOs) and abstains on most NO-GO items (20 of 36 read INSUFFICIENT_EVIDENCE because the teacher's confidence is low), so agreement is low whatever the thresholds.

**Full-system run (2026-12-03), INVALID, see the correction below.** All 74 labelled ideas went through the real Validate flow on the cluster (`python -m evaluation.run`, one item at a time, 45 minutes, 0 errors, p95 58 s per verdict, cost about $0.00006 per verdict on free tiers). Which models: the six scorers used `gemini-2.5-flash-lite` on Gemini's free tier (the `hosted-gemini` alias; the Groq free tier made every item time out and abstain, see below); the critic and the other agents used the Groq defaults. Two inputs were added to make the run possible and are limits of the result: an effort estimate for each idea (made by an AI from the idea text alone, before looking at any label; the system asks for effort and the set had none; the labeller has not reviewed them one by one, and they feed the feasibility gate),. Results: `eval/results/20261202T192928Z.json` (and `.cases.jsonl`).

| | Before (`t1`, `w1`) | After |
|---|---|---|
| Items scored | 74 of 74, 0 errors | same: the tuner recommends `keep_defaults` ("no held-out gain"), so nothing changed |
| Agreement / kappa | 0.297 (22 of 74) / 0.058 | same |
| False-GO (system GO, human NO-GO) | 0 | 0 |
| 4x4 confusion matrix (rows human GO, PIVOT, NO-GO, INSUFFICIENT; columns system in the same order) | `[[0,0,1,9],[0,0,4,12],[0,0,13,23],[0,0,3,9]]` | same |
| Thresholds | `T_go 70, T_no 50, floor 1.5` | unchanged |

**Correction (2026-12-03, issue #259).** These two runs produced no dimension scores at all (444 of 444 and 366 of 366 dimensions null), so they show only that the system abstains; they do not show why, and the explanation that was written here (evidence coverage) is not proven for these runs. What was checked afterwards: (1) the scorers ran on `gemini-2.5-flash-lite` on the free tier, whose real cap is 20 requests per day per model (Google's error on 2026-12-03: `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, limit 20), not the 1,000 per day assumed from memory; a run needs about 450 scorer calls, so almost every call was refused with HTTP 429 and turned into an abstention (the scorer logs also show rate-limit errors and `reply is not valid JSON` replies, whose cause was not isolated because the quota blocked further Gemini tests). (2) A probe of 3 items on the default model (`hosted-default`, gpt-oss-120b on Groq) gave valid JSON for every dimension and scored 2 of 18 dimensions (feasibility on L001, learning on L002, none on L003); the rest were the model's own answer `score null, reason "no evidence"` or were removed by the claim check. For L001 the 17 retrieved cards are a note CLI, a Google Docs exporter and Hacker News posts, none about complaints or alternatives to a Notion/Obsidian exporter, so for demand and competition the abstention is a real evidence-coverage result, as the model replied (raw replies checked directly for demand_pain and competition). So coverage is a confirmed cause on the default model and is a possible cause only on the Gemini runs. The matrices above are therefore not a valid before-matrix for threshold tuning and G13 is partly done. A rerun on the default model needs about 15k tokens per verdict against about 200k tokens per day per model, so about 11 items a day (runbook Option B); it is under way in daily batches and the matrices will be replaced when all 74 are done.

What these numbers are: not findings about the system. The run produced no dimension scores, so GO and PIVOT were impossible (the 0 false GO is automatic), and the agreement, kappa and recall figures measure the outage. The tuner's `keep_defaults` is not a result; `evaluation.cli tune` now refuses these files. The proxy proposal (`T_go 80, T_no 55`) stays unapplied.

Failed attempts, kept for the record: 4 items on the Groq free tier all stalled on the missing effort estimate; with estimates and the Groq free tier the scorers waited 40 to 160 s behind the 7,500 tokens-per-minute pacing and abstained (3 of 4 items); with the fine-tuned model as scorer the critic removed all six claims as unsupported.

How to reproduce, and two details Bilal's review asked for. Run record (images, models, how they were set): `eval/results/20261202T192928Z.run.md`; the model of the scorers is committed as config `l7` (alias `hosted-gemini`, `gemini-2.5-flash-lite`, chosen because the free tier allows about 1,000 requests a day against about 250 for the full flash model; the run itself set `MODEL_NAME=hosted-gemini` on the scorer by hand, the default stays `hosted-default`). The result file's `image_tag` is empty because the harness reads it from an environment variable that was not set; the cluster ran image tag `a208bd2`. Why 74 verdicts but 61 tuning cases, traced (issue #254): the live feasibility gate is not fed the labelled effort estimate. M3 sends M11 the effort that M7 computes (`estimated_effort_hours` in `services/analyst/.../features.py`: scope S, M or L at 60, 160 or 400 hours, times a skill factor, times 1.5 for a GPU idea on a laptop). For L015, "train a new large language model from scratch", the card's recorded gate input is 75 hours against 3,200 available, because the scope is inferred from clause count and a few keywords, so a one-sentence idea is scope S whatever its ambition. The labelled estimate is only used when the system asks for effort (a degraded run). My tuning-case builder, however, rebuilt each case with the labelled estimate, so for 13 rows (all INSUFFICIENT_EVIDENCE; 12 human NO-GO, 1 PIVOT) the replay disagreed with the card and the case was dropped. Fixed: the builder now uses the gate inputs the card itself records (`verdict_input.gate_inputs`; test in `jobs/evaluation/tests/test_cases.py`). A second full run with the fix (`eval/results/20261203T043158Z.json`, image tag `d905263`, 74 of 74 usable cases, 0 errors) gave the same confusion matrix and agreement (0.297, kappa 0.058) and the same tuner recommendation (keep the defaults). What is not fixed, and is a design limit for the team to decide: M7's effort estimate cannot exceed about 900 hours (400 x 1.5 x 1.5), so for any student with more hours than that the feasibility gate can never fire, and ideas far beyond the student's means pass it. Changing that changes every verdict, so I did not.

## 4. Knowledge base

**Sources and ethics.** Official APIs only: Hacker News (Firebase, Algolia), GitHub REST, Stack Exchange as the third keyless source (390 cards; ADR-009); Lobsters is off because its robots.txt forbids crawlers. Reddit and Product Hunt are credential-gated and optional. Terms, robots behaviour and limits: `docs/data-sources.md`, `config/sources.yaml`. M5 enforces https only, exact-host allow-list, public addresses only, robots.txt (24 h cache), per-domain Redis token bucket, no cookies or logins, redirects re-checked per hop, size caps, a 30 s overall deadline (`services/tools/README.md`). No private data is kept.

**Counts.** The committed corpus snapshot (`data/snapshots/cards-20261201.jsonl.gz`, exported from the live KB) holds 2,836 cards from three keyless sources: GitHub 1,007, Hacker News 1,039, Stack Exchange 790 (target: at least 1,500 from at least 3 sources, met). The first snapshot (`cards-20261127`, 1,387 cards, all contained in the new one) is kept because the retrieval labels were pooled on it and the retrieval evaluation below still runs on it; the 1,449 added cards are not labelled. Run on the new snapshot, the same 27 queries give hybrid+rerank Recall@5 0.452 and MRR@10 0.676 against 0.606 and 0.837 on the old one (measured 2026-12-01 before pinning). The drop is expected, not a regression of the search: the labels were pooled on the old snapshot, so a relevant card among the 1,449 new ones counts as a miss, and a larger corpus adds near-duplicates of the labelled answers. That is why the evaluation stays on the labelled snapshot until the new cards are labelled, and why the Recall and MRR below describe the smaller corpus. The niche counts in this paragraph were also computed on the 1,387-card snapshot. Mixed kinds: repos, products, requests, discussions, complaints. The corpus is developer-centric, which is why ideas outside developer tools have thin evidence and abstain. **Niches** (the real M7 code run on this snapshot, 2026-11-30): 94 niches, 47 rising and 47 flat, none saturated, 39 cards unassigned; the largest rising niches by their TF-IDF keywords are agent/ai/code (235 cards), saas/boilerplate/react (186), source/open/dashboard (76) and node/launcher/npm (56). Gaps: 0 with a minimum of 2 platforms, 15 with 1 (ADR-014).

**Retrieval.** Qdrant dense + sparse BM25 with RRF, cross-encoder rerank of the top 12 fused chunks, filters by date/source/niche, citations by `card_id` (`services/kb/src/svc_kb/services/search.py`, `docs/decisions/ADR-002-hybrid-search.md`). Evaluation: hand-written queries in `eval/retrieval/queries.yaml` (requirement: at least 20). `eval/retrieval/baseline.json` was re-baselined on 27 queries (hybrid+rerank Recall@5 0.606, MRR@10 0.837, `eval/results/retrieval-2026-11-29.json`); M6 reranks only 12 chunks of 600 characters to fit the CPU, which costs a little Recall@10 and raises MRR@10, and the gate allows 0.02 on Recall@5 and MRR@10. A test shows the gate can fail (a shuffled ranker falls below the baseline). Search latency was measured (`eval/results/search-latency-2026-12-01.json`): hybrid p95 about 50 ms meets the 500 ms target; hybrid with rerank, which Validate uses, is p95 about 0.66 s on the CPU, still about a third over. It was 2.7 s on 2026-11-30; sizing the ONNX threads to the pod quota (#219) brought it to 1.4 s, and running the query embedders on one thread, because their thread pools spent the CPU quota the reranker needed, brought it to 0.66 s. A higher CPU limit (6) gave no further gain. Fewer rerank candidates or a smaller reranker are the remaining options.

| Mode | Recall@5 | Recall@10 | MRR@10 | nDCG@10 |
|---|---|---|---|---|
| dense | 0.472 | 0.588 | 0.698 | 0.582 |
| BM25 | 0.406 | 0.511 | 0.669 | 0.500 |
| hybrid | 0.529 | 0.719 | 0.781 | 0.676 |
| hybrid + rerank | 0.606 | 0.730 | 0.837 | 0.695 |

Measured on 27 hand-written queries (24 pooled plus 3 unpooled; 3 more are unanswerable and checked separately) against snapshot `cards-20261127` (`eval/results/retrieval-2026-11-29.json`, `make test-retrieval`). Honest limit: the relevance labels were pooled with AI assistance and reviewed only by an AI (`eval/retrieval/LABEL_REVIEW.md` lists the weak labels), with no human spot-check, so these numbers are indicative; hybrid beats either single mode on every metric, and the reranker lifts MRR and Recall@5 while Recall@10 stays flat. `[screenshot 21]`

## 5. Fine-tuning

**Task.** One idea, one dimension, retrieved evidence in; `score`, `confidence`, `evidence_ids`, `reason` out. No verdict (`jobs/finetune/README.md`). **Settings**: base `Qwen/Qwen2.5-1.5B-Instruct`, QLoRA nf4, LoRA r=16 alpha 32 dropout 0.05 on q,k,v,o,gate,up,down, lr 2e-4 cosine, warmup 5%, early stopping on validation loss, seed 42, loss on assistant tokens only (`jobs/finetune/src/finetune/masking.py`), batch 2 x accumulation 8; deviations from the spec are listed in ADR-010. Export: merged, GGUF Q4_K_M, llama.cpp behind the M10 wrapper, hosted fallback through M5.

**Data (provisional, AI teacher).** No hand-checked set exists, so this run is labelled PROVISIONAL everywhere. A 7B teacher (`Qwen/Qwen2.5-7B-Instruct`, a free Kaggle GPU kernel) generated project ideas by domain, retrieved evidence by BM25 over the snapshot, and scored each idea on the six dimensions with the production prompts and rubrics (`scorer@v2`); a target was kept only if it parsed, cited evidence ids that were in its own prompt, and scored in half points. 946 training rows (from 1,584 teacher rows: 960 train, 180 eval and 444 on the 74 labelled ideas; invalid answers dropped), 177 held-out rows, split by idea with an overlap assertion against the labelled verdict set (the labelled ideas are never trained on). The 74 labelled ideas are scored by teacher, base and tuned student for the comparison. Reddit data is not used. Artifacts: `jobs/finetune/runs/kaggle-2026-11-29.json`, `eval/results/finetune_comparison-2026-11-29.json`; the 1,584 teacher rows behind these counts are published as `jobs/finetune/data/teacher_labels.jsonl.gz` (358 KB; `TEACHER_DATA.md` describes them); the adapter (74 MB) is not in git.

**Training.** LoRA r=16 on `Qwen/Qwen2.5-1.5B-Instruct`, 3 epochs, 90 steps, 13,574 s of GPU time on one Kaggle GPU (about 4 hours with generation, 15,079 s in all). Training loss fell from 0.301 (step 45) to 0.246 (step 90); the log starts at step 45 and the first half of the curve was not kept.

**Comparison (against the teacher, NOT against human labels; the hosted model was not run in this comparison).**

| Model | rows | valid JSON and real evidence ids | MAE vs teacher | within 0.5 of teacher | exact score match |
|---|---|---|---|---|---|
| base 1.5B, held-out ideas | 177 | 57.6 % | 1.608 | 6.2 % | 5.1 % |
| fine-tuned 1.5B, held-out ideas | 177 | 100 % | 0.455 | 78.0 % | 74.6 % |
| base 1.5B, the 74 labelled ideas | 430 | 47.0 % | 1.814 | 5.8 % | 5.4 % |
| fine-tuned 1.5B, the 74 labelled ideas | 430 | 100 % | 0.663 | 66.1 % | 62.6 % |

The real model was then exported and served (2026-12-02, `jobs/finetune/runs/real_serving.json`): the Kaggle adapter was merged on the CPU, converted and quantised to Q4_K_M (935 MiB, sha256 b2ee8ee4..., attached to the release `scorer-lora-v1-provisional`), and served by llama.cpp in the `llm-local` pod behind `POST /score`. A real `/score` request answered from it (`model: scorer-lora@v1`, 33 s) and, with the pod stopped, from the hosted fallback (`fallback: true`). On this 12-core CPU with 4 threads and real production-format prompts a score takes 25.6 s at p50 and 33.8 s at p95 (20 held-out prompts, valid JSON 100 percent, about 2.0 GB resident), against 3.6 s for the 570-token smoke prompts, so it is too slow for the Validate path (six dimensions inside a 60 s cache-miss target): hosted stays the default and the local model is a demonstration of the pipeline. The base, fine-tuned and hosted comparison on a hand-checked set is still open. The "MAE vs human" and hosted-model columns the spec asks for are open: there is no hand-checked human score set for the dimensions, only human verdict labels.

**AI check of 60 training examples (not a hand check).** At Taimoor's instruction a Claude session read 60 stratified training examples (10 per dimension) and recorded verdicts in `jobs/finetune/runs/ai_check-2026-11-30.jsonl`; no example is marked `hand_checked` (that stays a person's act, still 0). Only 21 of 60 (35 percent) hold up as written: 19 need another score, 12 cite the wrong cards, 8 teach something wrong (details in `jobs/finetune/runs/AI_CHECK_2026-11-30.md`). The training data is therefore noisy and the student, which matches the teacher, learned that noise: this fine-tune demonstrates the pipeline and is not a quality scorer.

**Taimoor read the same 60 by eye.** Taimoor states that on 2026-11-30 he went through the 60 examples himself, after the Claude check. That is his own attestation, recorded here.

**Taimoor's review records (60), with what they show.** Taimoor ran `finetune.review --reviewer taimoor`, and the tool recorded 60 accepted answers in `jobs/finetune/data/reviews/taimoor.jsonl` (checked_by, checked_at, original and final label per example). The records show 60 accepts, 0 edits and 0 skips, all written within 39 seconds (11:15:26 to 11:16:05), so the timestamps do not show time spent per example, and they sit next to the Claude check that found only 21 of the 60 holding up. They are included as Taimoor's attestation and the tool's output, not as proof of a per-example review; a reader should weigh them accordingly.

**Bilal's review records (60).** Bilal read the Claude check and gave his verdict on all 60 examples: he keeps Qwen's label on 36 and changes 24 (13 become abstentions, 11 get a new score). The verdicts are in `jobs/finetune/data/reviews/bilal.jsonl`; the 24 changes were written into the file directly on 2026-11-30. Taimoor's first 60 records were all accepts, so on those 24 examples the two reviewers differed. On 2026-12-02 Taimoor decided in chat to accept all of Bilal's verdicts on them, and Claude Code wrote those 24 records into `jobs/finetune/data/reviews/taimoor.jsonl` with the `applied_by` field saying so (they were not typed in the review tool); his other 36 records are unchanged. The merge check now reports 120 records, 0 conflicts and 60 hand-checked (`python -m finetune.dataset`: test 60). The 60 remain the members' attestation, not independently verified.

**Comparison of base, fine-tuned and hosted on the 60 hand-checked rows (2026-12-02).** **These 60 rows are training rows of the fine-tuned model.** Each has the same prompt as a `train` row in `jobs/finetune/data/teacher_labels.jsonl.gz` (all 44 ideas among them were trained on), and 36 of the 60 labels are still its training targets. The fine-tuned figures below therefore measure fit to data it saw, not generalisation, and cannot be compared fairly with base or hosted; the split-by-idea rule is not met for this table. All three got the same prompts and 800 tokens; the two local models are the Q4_K_M files served by llama.cpp with the JSON schema enforced (4 CPU threads), the hosted model is `hosted-cheap` (gpt-oss-20b, free tier, so cost 0). `jobs/finetune/runs/comparison-2026-12-02.json` holds every raw output. 27 of the 60 labels are abstentions, which a plain MAE cannot score (the "all 60" column counts an abstention label as 0), so numbers and abstentions are also reported apart.

| Model | MAE, all 60 (95% CI) | Within 1, all | MAE, 33 rows with a number | Within 1, those 33 | Abstain agreement, all 60 | Valid JSON | Real evidence ids | Latency p50 / p95 (s) |
|---|---|---|---|---|---|---|---|---|
| base | 2.10 [1.61, 2.60] | 0.48 | 1.03 | 0.76 | 0.63 | 0.85 | 0.91 | 22.8 / 39.8 |
| fine-tuned | 1.37 [1.04, 1.72] | 0.54 | 0.50 | 0.88 | 0.62 | 1.00 | 1.00 | 15.0 / 33.2 |
| hosted | 1.19 [0.84, 1.64] | 0.73 | 0.86 | 0.67 | 0.77 | 1.00 | 0.86 | 1.2 / 35.2 |

Reading it: only the base and hosted columns are measured on data the model did not train on: on the 33 rows with a number the base model's error is 1.03 and the hosted model's 0.86, and hosted abstains where the labels abstain more often (77 against 63 percent); the base model produces invalid JSON (15 percent) and invented ids (9 percent). The fine-tuned column is reported for completeness and supports no claim that fine-tuning helped; the fair figures for the fine-tuned model are the 177 held-out rows above, against the AI teacher. Nobody does well on risk (MAE 2.75 to 3.00). A fair three-model comparison needs a retrain without these 44 ideas, or hand-checked held-out rows. Limits: the labels are an AI teacher's drafts plus the members' attested checks, so this measures agreement with them, not accuracy; 60 rows is small (the intervals overlap); and the fine-tuned model was trained to imitate the same teacher.

**Comparison on 60 held-out rows (2026-12-03), the fair one.** The same three models on 60 rows whose ideas are **not** in the fine-tuning training data (`jobs/finetune/data/drafts_heldout.jsonl`, checked: none of the 60 ideas is a training idea). The labels are the teacher's drafts, which Taimoor accepted unchanged (60 accepts, 0 changed, recorded within seconds of each other: an attestation, not a per-example check; `jobs/finetune/data/reviews_heldout/taimoor.jsonl`). Everything else as above: Q4_K_M files on llama.cpp with the schema enforced for the two local models, `hosted-cheap` (gpt-oss-20b, free tier, cost 0) for the hosted one, 0 hosted errors; raw outputs in `jobs/finetune/runs/comparison-heldout-2026-12-03.json`. 8 of the 60 labels are abstentions, so numbers and abstentions are reported apart as before.

| Model | MAE, all 60 (95% CI) | Within 1, all | MAE, 52 rows with a number | Within 1, those 52 | Abstain agreement, all 60 | Valid JSON | Real evidence ids | Latency p50 / p95 (s) |
|---|---|---|---|---|---|---|---|---|
| base | 1.44 [1.11, 1.81] | 0.57 | 1.18 | 0.60 | 0.80 | 0.92 | 0.92 | 11.9 / 16.4 |
| fine-tuned | 0.55 [0.33, 0.79] | 0.85 | 0.35 | 0.90 | 0.88 | 1.00 | 1.00 | 9.8 / 14.1 |
| hosted | 1.12 [0.89, 1.38] | 0.78 | 1.16 | 0.52 | 0.70 | 1.00 | 0.72 | 1.4 / 39.0 |

Per-dimension MAE (all 60):

| Dimension | base | fine-tuned | hosted |
|---|---|---|---|
| competition | 1.50 | 0.50 | 1.83 |
| demand_pain | 2.95 | 0.83 | 1.08 |
| differentiation | 1.29 | 1.00 | 1.60 |
| feasibility | 0.22 | 0.15 | 0.83 |
| learning | 0.83 | 0.55 | 0.40 |
| risk | 1.44 | 0.44 | 1.00 |

Reading it: on ideas it has not seen, the fine-tuned model agrees with the labels far better than the base model (MAE 0.55 against 1.44; on the 52 rows with a number 0.35 against 1.18; valid JSON 100 against 92 percent) and than the hosted model (1.12), and it cites only real evidence ids (100 percent against 72 for hosted). This is what a model trained to imitate a teacher should do when scored against that same teacher's labels, so it shows that the imitation generalises to unseen ideas, **not** that the fine-tuned model is more accurate than a person or than the hosted model. The one dimension where it does not win is learning (hosted 0.40 against 0.55), the case where fine-tuning did not help here. Hosted is the fastest per call at the median (1.4 s) but its p95 (39.0 s) includes the free-tier pacing waits; the fine-tuned model takes about 10 s on this CPU. Limits: 60 rows, intervals overlap in places, labels are an AI teacher's, and the earlier 60-row table above (training rows) stays as the record of what was run first.

**The same outputs against a second AI review (2026-12-03): the lead does not hold.** Two fresh AI agents (no earlier context, 30 rows each, neither wrote the drafts) re-judged the 60 rows; they changed 38 labels, 28 are now abstentions (8 before) and they marked 26 as unsure. This is **AI review, not a hand check** (`jobs/finetune/data/ai_reviews_heldout/`). The saved model outputs, rescored with `scripts/rescore_heldout_ai.py` (an abstaining label counts as 0; "numbers" = rows where the model gave a number, as in the table above; "all 60" also counts a model abstention or unparsable reply as 0):

| Model (rows with a number) | MAE numbers, teacher drafts | MAE numbers, second AI review [95% CI] | MAE all 60, teacher / second review | numeric pairs only, second review (n) | abstains where the review abstains |
|---|---|---|---|---|---|
| base (49) | 1.44 | 2.24 [1.86, 2.64] | 1.64 / 1.98 | 1.55 (29) | 5 of 28 |
| fine-tuned (55) | 0.55 | 1.58 [1.28, 1.90] | 0.61 / 1.45 | 0.81 (32) | 5 of 28 |
| hosted (36) | 1.12 | 1.53 [1.06, 2.03] | 1.48 / 1.13 | 1.00 (26) | 18 of 28 |

Against the second review the fine-tuned model's lead over the hosted model is gone: level on rows with a number (intervals overlap) and **behind** it on all 60 rows (1.45 against 1.13), because it scores where the review finds no usable evidence. The large first-table lead mostly measured imitation of the teacher. The Guide 6.1 requirement that at least 60 examples are checked **by hand** and fixed is not met for this held-out set.

**A case where fine-tuning did not help.** The student learned to imitate the teacher, so every figure above measures agreement with an AI, not accuracy. Two measured limits: (1) it generalises worse to the real ideas than to generated ones (MAE vs teacher 0.455 on held-out generated ideas, 0.663 on the 74 labelled ideas; within-0.5 78 % against 66 %), because the training ideas are teacher-written; (2) the teacher is itself unproven: on the labelled ideas the proxy tuning run (section 3) shows teacher-scored verdicts agree with Bilal's human labels only 30 % of the time (kappa 0.14), so a student that matches the teacher faithfully inherits that gap.

## 6. AgenticOps results

Built and tested: JSON logs on every service; trace record schema (`schemas/trace_record.schema.json`) and client (`libs/common/src/common/tracing.py`), used by M3 and M5 `/llm`; per-run budgets in `config/budgets.yaml`, enforced in M3 by an atomic Redis check-and-charge (`libs/common/src/common/budget.py`, `libs/common/tests/test_budget_reserve.py`) and in M5 by page/byte limits; approvals above budget with a 600 s timeout counted as decline; versioned prompts (`prompts/`) and rubrics; evaluation harness (`jobs/evaluation`); injection defence (M5 sanitiser, `<evidence>` delimiters, critic). Also built: the trace store and `/runs/{id}/trace`, the prompt and rubric registry (a CI check fails on an unregistered change), the drift job and the dashboard. Replay (`make replay RUN=<run_id>`) was run on real stored runs on 2026-12-01 and reproduced the same verdicts (`docs/report/evidence/replay-2026-12-01.txt`).

| Result | Value |
|---|---|
| Trace and replay reproducing a verdict | `docs/screenshots/18-trace.png` shows the trace of a real run; the verdict is reproduced from the recorded scores by the verdict engine (golden vectors), and `make replay RUN=<run_id>` was run on real stored runs on 2026-12-01: run_2eadcbf788ef (3 recorded M11 verdict steps) and run_ab0f5de34294 (2) both reproduced the same verdict (`docs/report/evidence/replay-2026-12-01.txt`; a run with no verdict step, such as a Discover run, is refused by design) |
| Budget stops and approvals | covered by behaviour tests that pass (`services/orchestrator/tests/behaviour/test_orch_behaviour_budget_stop.py`, 20 tests, and `test_orch_behaviour_approval_declined.py`, 12: anything but an explicit approve is a decline, an unanswered approval expires as declined, the decline is traced); a run over budget stops with no final verdict |
| Behaviour checks (empty source, debate drop, budget stop, 3-round cap) | nine behaviour test files, 109 tests, all passing on 2026-11-30 (`pytest services/orchestrator/tests/behaviour`): empty source, debate drop, budget stop, the three-round cap, approval declined, cache hit, invalid scorer JSON, a poisoned page, tool timeout |
| Drift report | the drift CronJob ran on the cluster (`docs/screenshots/20-drift-report.png`): sources fresh, 1,449 new cards, verdict shares 0.50 PIVOT / 0.10 NO-GO / 0.40 INSUFFICIENT_EVIDENCE over the last 20 runs against 1.00 INSUFFICIENT_EVIDENCE over the 15 before, total variation distance 0.60 against a 0.20 threshold: flag `verdict_shift` (it fires because the verdict-saving fix and the scorer timeouts changed the mix, not because the corpus drifted) |
| Dashboard (cost per verdict, latency per agent, cache hit rate, fallbacks, blocked injections) | `agentops.dashboard` (`docs/screenshots/19-dashboard.png`): 92 real runs, cost per verdict $0.0064, per run $0.0024, total $0.224 on the free tier; scorer p50 120 s and gap analyst p50 55 s (free-tier throttling), 2,109 trace records with errors; cache hit rate 0 and fallbacks 0 (no model-call cache and one alias per agent); blocked injections are not shown because the gateway rail writes no trace records |

## 7. Platform

**GitHub flow.** `main` protected (PR only, 1 review, required checks); conventional commits; PR template `.github/pull_request_template.md`; `.github/CODEOWNERS`; the other member reviews. Evidence: `docs/screenshots/01-protected-main.png` (the rule for `main` from the admin settings page: 1 required approval, stale approvals dismissed, 24 required status checks), `02-pr-required-checks.png` (PR #229: 24 successful checks, each labelled Required, merging blocked until 1 approving review), `03-merge-conflict-pr.png` (PR #140, conflict resolved by merge commits).

**GitHub Actions** (`.github/workflows/pr-checks.yml`, every PR): `lint-type` (ruff, format, import-linter, mypy), `unit-tests`, `integration-tests` (testcontainers), `contracts` (schema drift), `docker` (matrix of 14 images, buildx, Trivy CRITICAL), `manifests` (generator drift, kustomize, kubeconform strict, kube-linter), `security` (gitleaks, pip-audit, Trivy fs), `commitlint`. UI and retrieval-gate jobs arrive with their artifacts.

**Jenkins** (`Jenkinsfile`): SCM polling every 2 min, nightly timer, stages Build, Push, Deploy, Smoke, Eval (nightly), rollback on failure. Status: the scripts exist and Jenkins ran the pipeline end to end on the kind cluster: runs 8 to 23 were green including smoke (run 23 on a tree identical to `main`; evidence files for runs 8, 16 and 23) (two defects found by the first full runs, an image that needed BuildKit and a fresh Jenkins home without `~/.kube`, were fixed in #115 and #123), and run 5 failed and rolled back as designed; logs are in `docs/report/evidence/jenkins-run-*.txt`. The Eval stage is skipped by its `when` condition outside the nightly, and the nightly run is off by default (it needs `EVAL_NIGHTLY=true` on the Jenkins job, because one labelled item costs about 15k LLM tokens and the full set does not fit the free tier in a day). `[screenshots 6, 7]`

**Docker.** One Dockerfile per service (`services/*/Dockerfile`): multi-stage, pinned `python:3.12.16-slim-bookworm`, non-root UID 10001, root `.dockerignore`, built from the repo root, tagged by commit SHA (`make images TAG=<sha>`), Trivy in CI.

**Kubernetes** (`k8s/`, ADR-005): kind + Calico, local registry `localhost:5001`, ingress-nginx, metrics-server, Kustomize `base/` + `overlays/dev`, namespace `idea-validator` with Pod Security `restricted`. Manifests are generated from one table in `scripts/gen_k8s.py` (test and CI job fail on drift): non-root, read-only root filesystem, no privilege escalation, seccomp RuntimeDefault, `/health` and `/ready` probes, ConfigMaps from `config/`, Secrets from `.env` (`scripts/create_secrets.sh`), a migrate Job (`k8s/base/jobs/migrate.yaml`), datastores (`k8s/base/data/`), gateway HPA (`k8s/base/hpa.yaml`), Ingress. Gateway and verdict run two replicas, also on the dev overlay (shown 2/2 on two nodes, and 60 of 60 health requests answered while one gateway pod was deleted: `docs/report/evidence/replicas-2026-12-01.txt`). NetworkPolicy: default deny, DNS, one rule per call-graph edge, internet egress only for `app: tools` (`k8s/base/netpol/`). `make netpol-test` (`scripts/netpol_test.sh`) shows a non-M5 pod failing and M5 succeeding. Rollback is `kubectl rollout undo`. Evidence: `docs/screenshots/08-pods-running.png`, `09-rollout.png`, `10-rollback.png`, `11-netpol-test.png`.

**Requests and limits.** Method: run `scripts/measure_resources.sh` (P11-T01) under a fixed load while sampling `kubectl top pod`; take p95 CPU and peak memory per service; set requests near p50 and limits at p95 plus headroom; commit the CSV. The measured run is committed as `eval/results/resources-2026-11-28.json` (per-service p95 and peak, derived requests and limits); the gateway and profile services are set from it in `scripts/gen_k8s.py` (gateway memory limit lowered from 384Mi to 192Mi against a measured 57Mi peak, CPU limit added), the others carried the generator defaults until the second pass on 2026-12-01 (`eval/results/resources-2026-12-01.json`, all 19 workloads, a real Validate and Discover run plus a login load and a search load). That pass found every workload except kb far below its request and limit (peak 63m CPU and 113Mi for the generic ones), so those defaults stay; the CPU limits that the script suggests (about 40m to 130m, twice the maximum) would throttle a service on a burst. Only kb changed: a search run uses the whole 4-CPU quota (p95 3.9 cores, 1.27 Gi of its 2 Gi), so its CPU request went from 250m to 1 core. The limits of this pass are stated in the file: the Validate run was still in the scorer stage when the watch ended and the Discover run failed at the LLM provider (HTTP 504), so the scorer, critic and ideation pods show light use. HPA: `docs/screenshots/25-hpa-scaling.png`.

**Security design.** Only M5 reaches the internet (NetworkPolicy). M5 connects to the checked address (no DNS rebinding). Fetched text is data: sanitised, wrapped in `<evidence>`, never obeyed, critic checks claims. Internal endpoints need `X-Internal-Token`; the browser talks to M1 only; JWT, argon2id with lockout, fail-closed Redis rate limits. Schemas validate inputs and outputs (`libs/common/tests/test_schema_drift.py`). No secrets in git (`.env.example` names only, gitleaks, `.pre-commit-config.yaml`). Checklist: `docs/harness/13_SECURITY.md`; first sweep recorded in `docs/`. Scans: the `security` CI job (gitleaks over the PR history, Trivy filesystem, pip-audit over the locked dependencies, one documented ignore for `PYSEC-2026-4240`, a client SDK that is not imported) and the `docker` job (Trivy on all 14 images) are green on every merged PR; GitHub Actions are pinned by commit SHA; a read of the whole tracked tree for key patterns found none (`docs/audits/2026-11-29/`).

**AI usage.** AI wrote much of the code and harness docs. `docs/ai-usage-log.md` records what was asked, what humans changed and what a human must review (one row per AI-assisted change; the labelled-set, fine-tune and retrieval-label reviews that were done by an AI are named as such). M11, M5 and auth code went through review agents and the other member's review. Decisions: `docs/decisions/` (ADR-001 to ADR-015).

## 8. Known limits and next steps

**Which companies receive idea text (data statement).** The model calls leave the cluster only through M5. The scorer, critic, ideation and clarify prompts contain the student's idea text, retrieved public evidence quotes and, for feasibility and learning, the profile facts (goal, hours, weeks, team size, compute, skills, interests); the user id and e-mail are never put in a prompt. Recipients: **Groq** (primary, free tier, `api.groq.com`), **Z.ai / Zhipu AI** (fallback alias `hosted-zai`, `glm-4.5-flash`, `api.z.ai`, free model; a China-based provider, added 2026-12-03 for the fallback chain, issue #285), and **Google** (optional alias `hosted-gemini` / `hosted-gemini-flash`, used for experiments only). The fine-tuned local model keeps everything inside the cluster. Free-tier limits and terms: Groq https://console.groq.com/docs/rate-limits, Z.ai https://docs.z.ai/, Google https://ai.google.dev/gemini-api/docs/rate-limits and the provider terms pages; the figures we rely on were measured on 2026-12-03 and are in `config/llm.yaml` comments, the terms texts themselves were not re-read for this report. Because a fallback provider may answer, every card records the answering model per dimension and a card answered by a fallback is not cached. **Capacity of the fallback (measured 2026-12-03):** the Z.ai free model answers one request at a time (parallel calls get HTTP 429, code 1302) and spends 1.2k to 2.7k tokens thinking per answer, so inside the 150 s chain budget it carries about two of the six dimensions of a validation; it is a last resort that avoids a total blank, and is not counted as fallback capacity for the demo. The free tier of the primary provider carries about ten validations a day (200,000 tokens per day, 10k to 20k per validation).

- A real Validate run now completes on the cluster and stores a card from real evidence (for example PIVOT 53 and PIVOT 60 with all six dimensions scored, gates passing, stable under 14 sensitivity runs), but the corpus is developer-centric (2,836 cards, but from developer sources), so ideas outside developer tools mostly abstain and end as INSUFFICIENT_EVIDENCE. That is the engine being honest about thin evidence, not a defect, and it limits how many ideas can be demonstrated as GO or NO-GO on real data.
- The scoring model's training labels come from an AI teacher. Both members reviewed the same 60 examples and accepted all of them (records in `jobs/finetune/data/reviews/`), but the record timestamps are not reliable review times, so this is an attestation, and a separate AI check found only 35 percent of those 60 hold up as written (`jobs/finetune/runs/AI_CHECK_2026-11-30.md`). The fine-tuned model is therefore a demonstration of the pipeline, not a quality scorer.
- Thresholds and weights are the starting values `t1`/`w1`. The full-system run on the 74 labelled ideas (2026-12-03, section 3) is invalid: it produced no dimension scores (issue #259), so it says nothing about agreement with the human labels and nothing was tuned. The proxy proposal (`T_go 80, T_no 55`, ADR-013) stays unapplied. The effort estimates in the labelled set are AI-made and not reviewed one by one.
- The sanitiser is heuristic (letter-spacing obfuscation is not caught).
- M7 clustering has no ground truth: niche names are TF-IDF keywords, quality is judged by reading the largest niches (section 4), not by a metric.
- **Discover rests on one platform (ADR-014).** The free sources give request and complaint posts from one platform only (Stack Exchange; Reddit is not allowed, GitHub has no issues connector). Our own gap rule asks for complaints from at least 2 sources, which finds 0 gaps on the real snapshot and 15 with a minimum of 1 platform. The code default stays 2; the dev cluster sets `GAP_MIN_PLATFORMS=1`, so Discover works but each gap is evidence from one community, and the card says how many platforms mentioned it. This does not touch the verdict evidence gate (3 independent sources on 2 platforms), which every Validate verdict still has to pass.
- What is left, stated plainly: the reranked-search latency target is still missed (p95 about 0.66 s against 0.5 s). The three-model comparison on 60 held-out rows is done (above) but its labels are the teacher's drafts accepted by a person, not independent human scores; a second review by AI agents changed 38 of the 60 and removed most of the fine-tuned lead (section 5). The independent fresh-clone run on a second machine, the GCR submission and the rotation of the keys that were pasted into a chat are reported done by Taimoor on 2026-12-03 (his statement; no receipt is stored in the repository). The contribution table is signed (typed names). `docs/audits/2026-11-30/DEEP_AUDIT.md` lists every finding.

## Appendix A. Requirement to evidence map

Status: built (code and tests), partial, not built.

### A.1 User stories

| ID | Requirement | Status | Where |
|---|---|---|---|
| U1 | Sign up, log in, save and edit profile | built (API and UI pages) | `services/gateway/src/svc_gateway/api/routes.py`, `services/profile/tests/integration/test_profile_api.py`, `scripts/smoke_test.sh` |
| U2 | Discover: ranked ideas with verdict and reason | built; runs on real data with one-platform gaps (ADR-014) | `services/orchestrator/tests/component/test_orch_discover.py`, `services/ideation/` |
| U3 | Watch agents live | built (SSE endpoint and the UI live run panel) | `services/gateway/tests/unit/test_gateway_streaming.py`, `services/gateway/tests/integration/test_redis_events.py` |
| U4 | Approve or decline deep search | built (API and UI approval prompt) | `services/critic/tests/unit/test_critic_approval.py`, `config/budgets.yaml` |
| U5 | Submit idea, answer only useful questions | built (API and UI; `docs/screenshots/extra-clarifying-question.png`) | `services/orchestrator/tests/component/test_orch_validate_graph.py` |
| U6 | Verdict card | built (engine, API and UI card; `services/ui/tests/verdictcard.test.tsx`) | `services/verdict/tests/component/test_verdict_api.py`, `schemas/verdict.schema.json` |
| U7 | What would make this GO, version 2 | built (API and UI); live What-if needed the prompt, timeout and model fixes of 2026-11-30 | `services/verdict/tests/unit/test_whatif.py` |
| U8 | Challenge | built (API and UI); the Skeptic runs in Validate step 6 (#207); live proof screenshots are 15 and 16 | `services/orchestrator/tests/component/test_orch_challenge.py`, `services/verdict/tests/unit/test_challenge.py` |
| U9 | Compare ideas, history | built (API and UI: History, My ideas, Compare) | `services/profile/tests/integration/test_storage_api.py`, gateway `/compare`, `/ideas` |
| U10 | INSUFFICIENT EVIDENCE explained | built (engine and UI; `docs/screenshots/17-ui-insufficient-evidence.png`) | `services/verdict/tests/unit/test_confidence_and_abstention.py`, `services/verdict/tests/unit/test_gates.py` |

### A.2 Modules

| Module | Status | Evidence |
|---|---|---|
| M1 | built (gateway and UI) | `services/gateway/tests/component/`, `services/gateway/tests/integration/test_redis_ratelimit.py` |
| M2 | built | `services/profile/migrations/`, `libs/common/tests/test_cache_keys.py` |
| M3 | built (deviations in README) | `services/orchestrator/tests/`, `services/orchestrator/README.md` |
| M4 | built | `services/scouts/tests/`, `config/sources.yaml`, `docs/data-sources.md` |
| M5 | built (connectors come with M4) | `services/tools/tests/`, `k8s/base/netpol/tools-internet.yaml`, `scripts/netpol_test.sh` |
| M6 | built (store, hybrid search, seed from the snapshot, retrieval measured) | `services/kb/tests/`, `eval/retrieval/queries.yaml` |
| M6i | built | `jobs/ingestion/tests/`, `data/snapshots/cards-20261127.jsonl.gz`, `make seed` |
| M7 | built; run on the real snapshot (94 niches, gaps with ADR-014) | `services/analyst/tests/` |
| M8 | built | `services/ideation/tests/unit/test_ideation_rules.py`, `services/orchestrator/tests/unit/test_orch_debate.py` |
| M9 | built | `services/validators/tests/`, `rubrics/` |
| M10 | partial (prompt builder, validation and hosted fallback built; the fine-tuned model is trained but its export and serving were not run) | `services/scorer/tests/`, `jobs/finetune/src/finetune/compare.py` |
| M10t | built (pipeline ran once on Kaggle with AI-teacher data, provisional; the hand-check of 60 examples by a person is open) | `jobs/finetune/`, `docs/decisions/ADR-010-finetune-on-local-8gb-gpu.md` |
| M11 | built | `services/verdict/tests/unit/`, `eval/verdict/test_vectors.json`, `config/verdict.yaml` |
| M12 | built | `services/critic/tests/unit/`, `services/tools/tests/unit/test_sanitiser.py` |
| M13 | built (traces, registry, drift, dashboard, evaluation harness) | `jobs/evaluation/tests/`, `libs/common/tests/test_budget_reserve.py`, `libs/common/tests/test_tracing.py` |
| M14 | built: Jenkins runs 8 to 23 green with smoke; rollback shown live (`docs/screenshots/10-rollback.png`) | `.github/workflows/pr-checks.yml`, `Jenkinsfile`, `k8s/`, `libs/common/tests/test_k8s_manifests.py` |

### A.3 Submission list

| Item | Status | Where |
|---|---|---|
| Repository incl. README that starts the system | partial | `README.md`, `docs/FRESH_CLONE_TEST.md`, `scripts/fresh_clone_check.sh`; the repository is public and `docs/screenshots/04-gha-green.png` was captured logged out (the GitHub header shows "Sign in") |
| Report <= 10 pages | built: `docs/report/REPORT.pdf` is 6 pages (`scripts/build_report_pdf.py`; screenshots are extra) | this file |
| Screenshots with captions | see `docs/screenshots/CHECKLIST.md` for the numbered list and what each shows | `docs/report/SCREENSHOTS_CHECKLIST.md` |
| AI-usage log | built, one row per AI-assisted change | `docs/ai-usage-log.md` |
| >= 3 ADRs | built | `docs/decisions/` |
| Signed contribution table matching git | table filled from git and the PR history; typed names, real signatures still to be added by the members | `docs/contribution.md` (verify with `git shortlog -sne main` and the `gh` commands at its top) |

# PROGRESS.md — Live Project State

> Agents: read this second (after CLAUDE.md) at the start of every session and update it at the end of every task.
> Humans: this is the single place to see where the project is.

> **2026-12-05 handover to Bilal:** the full state, blockers, open issues and plans are in `docs/handover/HANDOVER.md`. Where it disagrees with the rows below, the handover is newer.

## State on 2026-12-06 (afternoon; newest, read this first)
- Handover from Taimoor accepted (#359). The cluster runs on Bilal's laptop (one-node kind); every change since went through a PR with CI. Reviews recorded under the `T361` account include reviews written by Claude Code on his behalf, not only reviews he read line by line.
- Proof run and evidence: `docs/report/evidence/final/INDEX.md`. Metrics regenerated from files: `docs/report/evidence/final/eval-metrics-2026-12-06.md`; `scripts/evidence_check.py` verifies quoted figures in CI.
- **Labelled set, 74 of 74 valid** on one pinned model: agreement 33.8% (kappa 0.08) against 48.6% for always NO-GO, GO recall 0 of 10. Worse than a constant answer. A repeat of the PIVOT items gave 7 of 10 identical verdicts and two GOs, one of them false.
- Fixed today: profile save (#360), model fallback with unset keys (#361), hours what-if (#362), actions on saved cards (#363), Gemini model ids (#365), token-window queueing (#366), Gemini reply room (#368), touch targets (#374).
- The old trained model (scorer-lora v1) is loaded in the cluster and answers first, hosted models as fallback (`kubectl set env`; not in git). On the first 45 labelled ideas it answered 74% of scorer calls: agreement 46.7% against 42.2% for hosted alone and 51.1% for always NO-GO; never GO (`eval/results/run74-localfirst-2026-12-06/`).
- Not done: a confirmed GO or PIVOT; retraining the model; the budget-approval step triggering live (it needs fewer than 3 sources); feasibility/learning search queries and a bigger corpus; a screen-reader pass.
- The rows below predate this section.

## Status
| Field | Value |
|---|---|
| Current phase | **Built, merged and deployed on the kind cluster.** Validate works live (PIVOT 53 with six claims supported), a first validation is saved to M2 (History, My ideas), What-if got past its rewrite step, Discover returns ideas live on 2,836 cards (one-platform gaps, ADR-014; scorers abstain under free-tier load). Open work is evidence, not features: see "Not built yet / unproven". Hand-over: `docs/HANDOFF_2026-11-29.md`; audits: `docs/audits/2026-11-29/` and the deep audit against both PDFs, `docs/audits/2026-11-30/DEEP_AUDIT.md` (19 findings: 15 done, 2 partly done, 2 documented, 0 decisions, 0 open; all remaining work is Taimoor's, as steps T1 to T11 with exact commands and the definition of done in section 0 of that file; Bilal only reviews the PRs, does the oral and submits; the Kaggle and cluster items are all Taimoor's). |
| Current task | **PLAN v3 (issue #279, 2026-12-04): make the product give real answers, not only INSUFFICIENT_EVIDENCE and NO-GO.** Submission assumed 2026-12-06, freeze midday 2026-12-05. Phase 1 (claim check redesign: scorer@v4 verbatim facts plus assessment, M12 deterministic quote/name/number checks, relevance judge, one repair retry) is in review as #315 and #317 (M12 side merged: #313, #314); then Phase 2 (approved minimum-scored-dimensions rule), Phase 3 (#268 GitHub-issues ingestion re-opened, restore `cards-20261201` if not green), Phase 4 (one pinned scorer with the alias in git), Phase 5 (dev run, 74-item run, `make tune`), Phase 6 (proof table, screenshots, report at most 10 pages). Measured so far (files on main): 61-item labelled run, 23 percent of dimensions scored, agreement 29.5 percent against 41 percent for always NO-GO (#305); 26-idea dev run on a free Kaggle GPU scorer, 12 of 120 dimensions scored, 94 of 106 claims removed by the checker, 5 of 12 survivors supported on the idea (#309, #310). Free-tier quota no longer blocks measurement (Groq's cap is per model, #308); the claim rule did. Findings: `docs/audits/2026-12-03-judgment-day/AUDIT.md`. |
| Not built yet / unproven | Phases 1 to 6 of plan v3 as above; any GO or PIVOT on live data; retraining the fine-tuned model (#277); the 3-citation confidence scaling still unmeasured (#273); the valid 74-of-74 rerun after the fixes (provider quota); effort is a phrase rule: a 4,000 h floor for named huge ideas (#295), every ordinary idea about 75 h, PR #344 rejected and closed (#272); the optional provider keys (PR #345 not merged, no key); the Guide 6.1 hand check of the held-out 60 (AI review only, PR #288, #287); done since this note: admission limit (#348) and search latency re-measured, p95 383 ms idle (#349); the Kaggle GPU scorer is hand-wired in the live cluster and not in git (Phase 4). |
| Last green main commit | `0e3ce2d`, merge of #330 (2026-12-05); CI status of that commit not re-checked for this edit. Open PRs at this time: #329, #331, #332 (see "State on 2026-12-05") |
| Last Jenkins deploy | run 44 (2026-11-29): Build, Push, Deploy, Smoke green on the local deploy branch (main plus #191 to #195). Runs 24, 26, 29 to 33 failed on disk full, a bad cached npm layer and Docker bridge DNS (fixed by building on the host network, #182); run 36 failed and rolled back on a real bug (critic image prompt, fixed in #187) |
| Cards in KB | 2,836 live (Hacker News 1,039, GitHub 1,007, Stack Exchange 790 after the first `ingest-raw` run, #180); the committed snapshot `cards-20261201` has all 2,836 (target 1,500, met); `cards-20261127` (1,387) is kept as the retrieval-evaluation snapshot. Lobsters is off (robots.txt) |
| Retrieval baseline (Recall@5 / MRR) | 0.606 / 0.837 (hybrid+rerank, 27 queries, AI-reviewed labels, `eval/retrieval/LABEL_REVIEW.md`; no human spot-check) |
| Fine-tune examples (total / hand-checked) | 946 train rows, 177 held-out, all AI-teacher scored (provisional); 60 reviewed by each member (attested, not verified), 60 AI-checked (35 percent hold up: jobs/finetune/runs/AI_CHECK_2026-11-30.md); Bilal's 60 review records are his verdict after reading the Claude check: Qwen's label kept on 36, 24 changed (13 abstentions, 11 new scores); Taimoor's records are unchanged (60 accepts), so those 24 are reviewer disagreements and only 36 examples count as hand-checked until Taimoor revisits them. Student 1.5B: valid output 58 to 100 percent, MAE vs teacher 1.61 to 0.45 (held-out) |
| Labelled verdict set | 74 items, Bilal's human labels (10 GO, 16 PIVOT, 36 NO-GO, 12 INSUFFICIENT_EVIDENCE); the second labeller is a blind AI (agreement 0.446, kappa 0.268) |
| Proxy tuning (ADR-013) | before: agreement 0.297, kappa 0.139, 4 false GO; proposal T_go 80 / T_no 55 cuts false GO to 0 and held-out cost 26 percent; NOT applied |
| Free-tier limit that bites | one Validate is 10 to 20k tokens; Groq's 8k tokens a minute and its daily cap are per model (three models, #308); concurrent runs make the scorer return 429 and abstain. Run one thing at a time; the Kaggle GPU scorer (hand-wired, not in git) has no quota but ran about 130 s an idea |

## State on 2026-12-05
- **Merged on main:** everything up to and including #330 (`0e3ce2d`), among them the repair retry (#317), the dev-freeze audit (#327) and related items on cards (#330); the "Current task" row above predates these merges.
- **Open and unreviewed:** #329 (proof folder with screenshots and outputs of tag a92f244), #331 (policy source so the risk dimension has citable evidence) and #332 (Stack Exchange softwarerecs so demand has evidence; stacked on #331). Taimoor's PRs: Bilal has not reviewed them.
- **Unproven:** main's tag has no GO or PIVOT on live data (risk had no citable evidence). On the branch builds of #331 and #332 the 26 dev ideas gave 1 GO, 2 PIVOT, 12 NO-GO and 11 INSUFFICIENT_EVIDENCE, with 39 of 156 dimensions scored; the GO scored through a fallback model. Source: `docs/report/evidence/final/INDEX.md` on branch `docs/final-evidence` (not on main). Discover (U2) failed on the proof tag. Section B of the fresh-clone test and the README-only walkthrough were not run.

## Team
| Role | Name | Roll no. | GitHub | Owns |
|---|---|---|---|---|
| Dev A (Platform, Data, Ops & UI) | Taimoor | 24i-3015 | T361 | M14, M5, M4, M6i, M6, M1 UI, M10t, M10 (serving), M13 (ops) |
| Dev B (Decision, Agents & Analysis) | Bilal | 24i-3166 | IfBilal | M11, M2, M1 gateway, M3, M9, M8, M7, M12, M13 (eval) |

## Current task plan
Dev B order after the merged foundation: finish in-review PRs (M2 storage #15, M5 hardening #22, LLM proxy #23) -> M3 Validate graph + budget ledger (subagent, resumes after the limit reset) -> M8 agents (subagent) -> M7 analyst (needs M6) -> gateway run/ideas/SSE endpoints -> Discover graph + challenge/what-if -> M13 eval harness -> behaviour tests -> verdict tuning (needs the labelled set, see eval/labelled/) -> Phase 11/12. Blocked on Dev A: M6 KB, scouts/ingestion (data), Kustomize/Jenkins (deploy).

## Phase checklist
| Phase | Status | Testing gate | Security gate |
|---|---|---|---|
| 0 Bootstrap & contracts | ✅ | ✅ | ✅ |
| 1 Walking skeleton on K8s | ✅ | ✅ | ✅ |
| 2 Foundations (M11, M2, M5) | ✅ | ✅ | ✅ |
| 3 Data (M4, M6i, M6) | ✅ | ✅ | ✅ |
| 4 Niches & features (M7) | ✅ | ✅ | ✅ |
| 5 Validate workflow | ✅ | ✅ | ✅ |
| 6 Discover workflow | ✅ | ✅ | ✅ |
| 7 UI complete | ✅ | ✅ | ✅ |
| 8 Fine-tuning & M10 | 🟡 | 🟡 | 🟡 |
| 9 AgenticOps | ✅ | ✅ | ✅ |
| 10 Verdict tuning | 🟡 | 🟡 | 🟡 |
| 11 Hardening & evidence | ✅ | ✅ | ✅ |
| 12 Report & submission | 🟡 | 🟡 | 🟡 |

- 2026-11-30: deep audit of `main` against both PDFs (`docs/audits/2026-11-30/DEEP_AUDIT.md`): the code and platform match; the verdict tests and the full non-integration suite pass (5,761 passed). Fixed in the audit PR: the report's rerank wording and the nightly-evaluation note (G4, G5), plus 20 UI keyboard tests (G16). Branch protection (G1) was applied afterwards: `main` now requires the 24 checks.
- 2026-11-29: judgment-day audits (5 reports in `docs/audits/2026-11-29/`) and a full handover in `docs/HANDOFF_2026-11-29.md`: read it first; it ranks the remaining work (Discover has no data, tuning needs the GPU laptop, security and doc fixes).

## Gate log
| Phase | Testing | Security | Date | Commit | Notes / evidence |
|---|---|---|---|---|---|
| 0 to 7, 9, 11 | green | reviewed (several rounds) | 2026-11-29 | main | clean-checkout audit (ruff, lint-imports, mypy, 5,700 tests, 220 UI tests all pass); security audit found 1 high and 5 medium, fixes are PRs #156 and #157 (open), the rest are tracked in docs/report/MARKS_TABLE.md and the audit notes |
| 8, 10, 12 | in progress | n/a | 2026-11-29 | main | fine-tune run (Kaggle), tuning run (LLM budget) and report cells still open |

## Completed tasks
| Task | PR | Date | Notes |
|---|---|---|---|
| P0-T03 uv workspace, tooling, pre-commit | #12 | 2026-11-26 | Dev A's task, done early by Dev B to unblock |
| P0-T04 Pydantic schemas + drift test | #12 | 2026-11-26 | 12 models mirror `schemas/*.schema.json`; worked-example verdict is raw engine output (see 27) |
| P0-T05 libs/common (config, logging, http, tracing, errors) | #12 | 2026-11-26 | |
| P0-T09, P0-T10 README, AI log | #12 | 2026-11-26 | |
| P1-T01 service template + app factory | #12 | 2026-11-26 | Podman and Docker 29 builds verified |
| P1-T02 13 stub services | #12 | 2026-11-26 | all 13 images build |
| P2-T09 (rest) gateway: register/login/JWT, /profile, rate limits, CORS, security headers, 32 KiB body limit | in review | 2026-11-27 | 117 tests; limiter shared through Redis |
| P0-T07 CI workflow (Dev A) + trivy pin | #16 | 2026-11-27 | merged; Trivy found real CVEs, base image bumped in #21 |
| P2-T09 gateway: auth, JWT, /profile, Redis rate limits, headers, body limit | #17 | 2026-11-27 | security-reviewed; trusted-proxy hops, fail-closed limiter |
| P2-T10, T11 M5 fetch pipeline: SSRF guard, robots, rate limits, cache, sanitiser | #18 | 2026-11-27 | merged before its security review finished; fixes in #22 |
| P5-T01..T03 M9 scorers + M10 hosted wrapper | #20 | 2026-11-27 | built by a subagent, 662 tests; needs M5 /llm (#23) and M7 features to run end to end |
| P5-T04 M12 critic + rails + approval evaluation | #19 | 2026-11-27 | Taimoor's review found a real hard-rule-2 gap (names must be in evidence), fixed |
| M5 security hardening (ReDoS 12 s -> 0.0 s, compression, deadlines, cache, source-by-host) | #22 | 2026-11-27 | open |
| P2-T12 M5 LLM proxy | #23 | 2026-11-27 | open, ADR-008 |
| P2-T07 rest, P2-T08 M2 storage + Redis verdict cache | #15 | 2026-11-27 | open, approved except sync |
| P2-T01..T05 M11 verdict engine | #12 | 2026-11-26 | 24 golden vectors, 99% coverage, verdict-guardian reviewed twice |
| P2-T06 M2 tables + Alembic | #12 | 2026-11-26 | |
| P0-T07 pr-checks workflow repaired | #16 | 2026-11-27 | actionlint clean; ui-tests, retrieval-gate, manifests jobs added with their artifacts (P1-T03, P3-T12, P1-T05) |
| P1-T04 k8s_up.sh | #13 | 2026-11-27 | merged, NOT verified end to end (inotify limit, see Blocked) |
| P1-T04 k8s_up.sh verified end to end + guard against wrong kubectl context + `make k8s-verify` | this PR | 2026-11-27 | /usr/local/bin/kubectl is k3s here: scripts pin KUBECONFIG; Calico enforces NetworkPolicy |
| P3-T01 data sources doc + ADR-009 | this PR | 2026-11-27 | Reddit/Product Hunt optional; 3 keyless sources; limits marked V/R/H |
| /llm live against Groq | this PR | 2026-11-27 | both configured models were retired (404): config fixed, live availability test added |
| M5 hardening round 2 (adversarial findings on #22/#23) | this PR | 2026-11-27 | NFKC 30 s -> 1.6 s, redirect to disabled source, overall deadline, /llm worst-case estimate + TraceRecord |
| P1-T05 Kustomize base (generated), P1-T07 NetworkPolicies from the call graph | this PR | 2026-11-27 | kubeconform strict 57/57, kube-linter clean, server dry run clean; datastores ran under restricted PSA with data surviving restarts; edges enforced live. UI, CronJobs and Jobs still to add |
| P1-T06 secrets, P1-T08 deploy step, P1-T09 smoke test, migrate Job | this PR | 2026-11-27 | all 13 services + 4 datastores running on kind, 0 restarts; `make smoke` passes (register, login, profile round trip through the ingress). Jenkins and rollback (P1-T08 rest) still open |
| P2-T13 (rest) atomic budget ledger (`BudgetLedger.reserve`, Lua) used by the orchestrator | this PR | 2026-11-27 | real-Redis race test: 40 parallel reservations admit exactly the limit; same scenarios pass on the in-memory emulation |
| P0-T06/T08 dev compose stack + Makefile targets, P1-T07 netpol_test (issues #31, #32 part) | this PR | 2026-11-27 | `make up` healthy, `make migrate` creates the app schema, `make netpol-test` passes on the live stack with a negative control; seed/eval/replay say which task they wait for |
| ADR-009 sources in the schemas: lobsters and stackexchange added to Source, both JSON schemas and the data model | this PR | 2026-11-27 | a test pins the same set in every place; prerequisite for #29 and #30 |
| P2-T07 (part), P2-T09 (part) M2 auth + profiles | #12 (merged) | 2026-11-26 | layering enforced by import-linter |
| P2-T07 (rest) ideas, versions, verdicts, runs, approvals, compare; P2-T08 Redis verdict cache | in review | 2026-11-27 | keys built by `common.cache_keys`; hit/miss counters on `/metrics` |
| P8 Phase A (M10t): pipeline pieces, QLoRA train script, export, CPU serving benchmark | this PR | 2026-11-27 | gpu-session. RTX 3060 Ti 8 GB, Windows 11. Smoke (synthetic): 50 steps 382 s, peak VRAM 4.24 GB, 1118 tok/s; Q4_K_M 935 MiB, CPU p50 3.6 s / p95 5.5 s (570-token prompt, 4 threads), peak RSS 1.86 GB; quantisation damage 0.1 mean abs score diff. Real data and hand-checks still missing (see Blocked) |
| P1-T03 slice 1: UI shell (Vite, React 19, TS, Tailwind v4, TanStack, zod), runtime config.js, nginx-unprivileged image, ui-tests + docker-ui CI jobs, ui in the k8s generator | this PR | 2026-11-27 | gpu-session. 32 Vitest tests, tsc/eslint/build clean; k8s generator + manifests tests updated (ui: uid 101, 8080, /healthz, own Ingress for `/`). Image NOT built on this PC (no Docker): CI docker-ui job is the first real build; screens come in slices 2-9 |
| P8-T07 scorer serves the GGUF first (llama.cpp client, constrained JSON, retry once, hosted fallback, abstain, warm-up readiness) | this PR | 2026-11-27 | gpu-session. 140 scorer tests; verified live: wrapper + llama-server with the smoke GGUF, then server killed: fallback to hosted logged (`scorer_fallback_total{reason=unavailable}`). k8s sidecar + model-import Job still to do (laptop-session) |
| P1-T03/P7 slice 2: auth pages, protected routes, token store, profile page | this PR (stacked on the shell PR) | 2026-11-27 | gpu-session. 67 Vitest tests; token in sessionStorage with expiry, open-redirect guard, one generic login error, Retry-After shown, 401 logs out. Not run against the real gateway in a browser yet (Playwright slice 9) |
| P7 slice 3: live run panel (fetch SSE with Last-Event-ID reconnect, run-state reducer), numeric question card, approval dialog, Validate page | this PR (stacked) | 2026-11-27 | gpu-session. 100 Vitest tests; parser verified split at every byte; reducer matches M3's real statuses (awaiting_input/awaiting_approval) and numeric `range` questions. Verdict card is slice 4; not yet driven against the real gateway |
| P8 serving benchmark with production-length prompts (886 tokens mean) | this PR | 2026-11-27 | gpu-session. Q4_K_M, Ryzen 5 5600: p50 7.2 s / p95 9.8 s at 4 threads (6.6 / 9.5 at 6), peak RSS 1.93 GB, 100% valid objects with constrained decoding. A 1-2 CPU pod will be 2-3x slower (15-25 s per score): size scorer slots/replicas accordingly. Synthetic weights: re-measure with the real model |
| P7 slice 4: verdict card (settled, insufficient-evidence, gate-failure NO-GO, partial/no-verdict variants), safe evidence links, claim list with Challenge hook | this PR | 2026-11-27 | gpu-session. 129 Vitest tests built on the real worked example; a card with `verdict: null`/`partial` or malformed never shows GO/PIVOT/NO-GO or a score; links only http(s) with noopener. Challenge/what-if actions are slice 5 |
| P7 slice 5: challenge a claim and what-if (suggested or custom change) with outcome views, version chaining, approval during a run | this PR | 2026-11-27 | gpu-session. 162 Vitest tests on real M11 fixtures; results parse fail-closed (a removed outcome needs its saved card; partial/unknown is never 'defended'); one action at a time with an idempotency key per action. Not yet run against the real gateway/orchestrator in a browser |
| P3-T07..T09 M6i ingestion job, snapshot/restore, seed Job (taken over from #30) | #69 | 2026-11-27 | Dev B agent; security review applied (ReDoS, snapshot round trip, size caps, mandatory manifest, SHA-pinned seed Job, ingest token) |
| P3-T02..T06 M4 scouts (HN, GitHub, Stack Exchange keyless; Reddit/Product Hunt off), CronJobs | #72 | 2026-11-27 | Dev B agent; security review applied (entities inert, advisory lock, private hosts rejected); Lobsters disabled (robots) |
| P5 M3 restart recovery (leases, checkpoint allow-list, budget claims, events replay) | #67 | 2026-11-27 | Dev B agent; security review applied |
| P1-T08 Jenkins fixes (kube guard on eval stage, plugin pins, kubeconfig validation, ADR-012) | #85 | 2026-11-28 | review fixes pushed on Taimoor's branch by a Dev B agent; no Jenkins run yet |
| P9-T04/P10-T03 eval metrics, regression gate, tuning (k-fold, false-GO weighted) | #43 | 2026-11-27 | no labelled set yet |
| P9-T01/T02 M13 trace store + replay | #94 | 2026-11-28 | merged after a security review (ReDoS, ingest ordering, per-run caps, owner filter, replay checks); registry/drift/gateway trace route in #97 |
| P4/P5 approvals ownership check (M2) | #93 | 2026-11-28 | merged; closes #34 |
| AI-draft verdict labels (74 ideas, NOT the human set) | #90, #91 | 2026-11-28 | merged; humans must label independently first (issue #92) |
| Judgment day, automated part 1 (2026-11-28, Dev B laptop) | this PR | 2026-11-28 | full suite on a clean worktree of main with real Postgres 16 and Redis 7 (podman): 5,745 passed, 7 skipped, 0 failed; `scripts/fresh_clone_check.sh` against the GitHub main: OK (clone, sync, lint, mypy, unit tests, golden vectors, schema drift, generated manifests, dev-env). Skipped here, no tools on this laptop: compose config, kustomize/kubeconform/kube-linter (CI covers them). Not yet done: browser test as a layman, full Jenkins run, GO/PIVOT/NO-GO on real data |
| First real verdict end to end and a green Jenkins run (2026-11-28/29, Dev A) | this PR | 2026-11-29 | Jenkins runs 8 to 16 green (Build, Push, Deploy, Smoke; docs/report/evidence/jenkins-run-8-2026-11-28.txt, jenkins-run-16-2026-11-29.txt). Live Validate on the kind cluster with real KB evidence (15 sources, 3 platforms): **PIVOT, score 53.0, confidence 0.58, STABLE**, weakest dimension feasibility, all four gates pass, all six claims supported by the critic (docs/report/evidence/live-verdict-2026-11-28.json). Getting there took five fixes found only by running it live: M5 token pacing + reasoning_effort for the free tier, a model with unspent daily quota (hosted-qwen), critic card aliases and stack words, the run id reaching the LLM judge, scorer prompt v2 (reasons restate evidence). One idea, one run, one hosted model: this shows the path works, it is not an accuracy measurement. Not yet done: browser test as a layman, fine-tune Phase B |

## Blocked / Needs human
- [x] Hand-check (P8-T03): both members reviewed the 60 examples; records are on main and described as attestation (M10-03 partial). Original note: Taimoor must push `jobs/finetune/data/drafts.jsonl` first (the same 60 stratified examples; issue #220); then one person runs `uv run python -m finetune.review --reviewer <name>` through all 60 (a person at a terminal; never simulated). The assignment asks for at least 60 examples checked by hand, not for both members. One person can do all 60 (about 1 to 1.5 hours); to split them, give each person a separate drafts file (`--drafts`), because the tool shows every example from the first one to each reviewer. Until then the test set cannot be called hand-checked.
- [x] GitHub repo + branch protection (done 2026-11-26; add required status checks once CI works)
- [x] Dev A: fix `.github/workflows/pr-checks.yml` (fails with a workflow-file error; `mypy services libs jobs` line must become `uv run mypy`) (P0-T07)
- [x] LLM provider API key → local `.env` (never commit) (Groq key set 2026-11-28)
- [x] Proxy tuning run done (#175) and its t2/w2 proposal deliberately not applied: ADR-013. The real-system run below is only needed if the thresholds are to change.
- [ ] **Dev A (T361): run the real evaluation on the cluster laptop and open a PR with the results; steps in `docs/TUNING_RUNBOOK.md` (asked on #92). Dev B applies the tuned values after.**
- [ ] **LLM budget for the tuning run (paid resource): one real verdict costs about 15k tokens and the free tier allows about 200k tokens per model per day, so 74 items (about 1.1M tokens) do not fit in a day; needs a paid key or a multi-day run on a subset. Without it the before/after matrices cannot be produced.** (P10-T02/T04)
- [x] Second label column: filled by a blind AI labeller at Taimoor's instruction (#153); 33 of 74 agree, 41 differ and Bilal's human label decides every difference. The set therefore has one human labeller plus an AI second opinion, not two humans: the report must say so.
- [ ] GitHub token; Reddit app credentials; Product Hunt developer token (request on Day 1)
- [x] (done 2026-11-27, verified: 3-node kind + Calico + ingress + metrics-server; `make k8s-verify` proves NetworkPolicy enforcement; persist the sysctl in /etc/sysctl.d/99-kind.conf to survive a reboot) **kind needs `sudo sysctl -w fs.inotify.max_user_instances=512`** on Taimoor's laptop (currently 128; kubelet/nodes fail to boot while minikube + civicpulse also run). Persist in /etc/sysctl.d/99-kind.conf, then re-run `make k8s-up` (P1-T04 not yet verified end to end)
- [ ] Decide which laptop hosts kind + Jenkins (≥ 16 GB RAM)
- [ ] Colab / Kaggle account for fine-tuning
- [ ] Ask instructor the open questions in `docs/harness/27_ASSUMPTIONS_AND_OPEN_QUESTIONS.md` §B

## Decisions made during build (link ADRs)
- ADR-008 (M5 LLM proxy is a thin OpenAI-compatible adapter; LiteLLM stays pluggable).
- Three recurring jobs run the Dev B routine (incoming PRs, outgoing PRs, development + subagents). Subagents: max 3, Sonnet, worktrees; usage limit resets 17:10 PKT and the development job resumes them.
- ADR-001..007 (initial) in `docs/decisions/`
- Ownership rebalance (before Phase 0): UI moved Dev B → Dev A; M7, M12, M8 Skeptic/Change Suggester moved Dev A → Dev B (see 18 §1, 27 §A).

## Tracked follow-ups (not blocking a merge; do not lose them)
**M3 orchestrator (from the #27 review)**
1. ~~Budget check and charge are not atomic~~ DONE 2026-11-27: `BudgetLedger.reserve` is one Lua check-and-charge; StepRunner uses it; verified against real Redis (old sequence admitted 40 of 40 for a limit of 10, new admits exactly 10).
2. Restart recovery (decided 2026-11-27: fail cleanly, no resume): `RunService._runs` is in memory, so a restarted M3 forgets in-flight runs. The gateway treats any run M3 does not know and M2 still calls non-terminal as `failed` and corrects the M2 mirror (tests in test_gateway_runs_api.py); a `cancelled` run now keeps its state and closes its stream (was reported failed). Resuming from the Postgres checkpointer is not implemented.
3. Spec deviations are listed openly in `services/orchestrator/README.md` (no M12 `/rail/input`, no M8 `/skeptic` so the -0.5 challenge penalty cannot apply yet, stability only traced, approval only for deep search, clarify after scorers, `scorer_concurrency` unused).
4. Ownership: M3 never compares `user_id` (GET/answer/approve are by run id and predictable question/approval ids). Acceptable only because M1 is the sole caller; the gateway run endpoints (P5-T07) must enforce it and have a cross-user test.
5. Trace inputs are an `input_hash` only (docs/harness/13 §8). The cache key has no `user_id` (safe only while idea ids are globally unique, which M2 guarantees). Register `RunStatus` with LangGraph's msgpack allow-list before strict mode becomes the default.
6. Not verified: real Redis/Postgres under true concurrency, and that M5/M4 write tokens, pages and cost into the same `budget:{run_id}` hash.

## Lessons / notes for future sessions
- Docker is not installed system-wide. A rootless Docker 29 lives in `~/.local/docker-rootless` (start: `DOCKERD_ROOTLESS_ROOTLESSKIT_NET=pasta ~/.local/docker-rootless/bin/dockerd-rootless.sh`, then `DOCKER_HOST=unix:///run/user/1000/docker.sock`). Its published ports do not reach the host here; use Podman (`podman run -p`) for local databases and set `TEST_DATABASE_URL` / `TEST_REDIS_URL`. CI uses real Docker + testcontainers.
- A bare `models/` line in `.gitignore` hid every Python `models/` package from git (found in review of #12). Ignore rules for ML weights must be anchored (`/models/`); `libs/common/tests/test_repo_hygiene.py` now fails if source files are ignored. Always verify a PR from a fresh clone (`git clone`, `uv sync --all-packages`, `make lint typecheck test`), not from your working tree.
- Stacked PRs: merge with "Create a merge commit", never squash (squash makes the PRs above it conflict).
- Pytest loads shared fixtures with `-p common.testing`; two `conftest.py` files with the same name confuse mypy, so name helpers uniquely.
- `ruff format` rewrites files after the pre-commit hook runs; if a commit fails on end-of-file fixes, re-stage and commit again.

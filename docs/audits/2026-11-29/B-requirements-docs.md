# Audit B: requirements and deliverables vs reality (main @ e29371d, detached, read-only)

Status codes: **B** = built and evidenced, **BU** = built, unevidenced (code/tests exist, never shown working end to end), **P** = partial, **N** = not built.
"Evidence" names a file in the repo. Live cluster state, PR counts, Vitest run, Kaggle were NOT verified (see Not checked).

## Confirmation of the three live findings

(a) **CONFIRMED, and stronger than stated.** Script over `data/snapshots/cards-20261127.jsonl.gz`: 1,387 cards = repo 500 (github), product 497 (hackernews), request 388 (stackexchange), complaint 2 (stackexchange). Every card has `platforms == [source]`. `gaps.py` needs `len(group) >= 3` AND `len(platforms) >= 2` per cluster (`GapConfig` defaults 3 and 2; no caller passes another config). All complaint/request cards are stackexchange only, so the platform test can never pass on this snapshot: zero gaps for every niche. `discover_nodes.py:118` then notes "no gaps found" and `ideation/services/ideator.py:59` returns nothing when `not gaps`. Discover = zero ideas on the shipped data, and this is structural (single platform), not a tuning problem. FR-U2b is unmeetable until a second platform has complaint cards (wider scouts #130 "not yet run").

(b) **CONFIRMED.** `POST /internal/verdicts` is defined in `services/profile/.../api/routes.py:141` and called only from `services/profile/tests/integration/test_storage_api.py`. Gateway `clients/ideas.py` has no verdict writer and no `PUT .../versions/{v}` caller either (grep: nothing in gateway or orchestrator). Gateway reads `verdict_payload` (ideas.py:56) that nothing on main ever writes. Consequence: History (FR-U9), Compare (FR-U9) and "idea versions with a verdict" show no verdict for runs started from main. Only the Redis verdict cache and the run mirror hold the result.

(c) **CONFIRMED.** `services/ui/src/components/VerdictCard.tsx:235` and `routes/idea.tsx:156`, `compare.tsx:48` render `String(card.confidence)` with no rounding; the file comment says "M11 already rounds", but `grep round(` on confidence in `services/verdict/src` finds nothing, so 0.26666666666666666 is shown. Related: PROGRESS/MARKS claim live confidence 0.58; fine, but any 1/3 fraction prints long.

## Additional findings from reading code

- **Validate-step-6 Skeptic never runs.** `validate_nodes.py:714` runs `_skeptic` only if `state.structured_idea`; no code anywhere sets `structured_idea` (only the field definition, `models/state.py:43`). `services/orchestrator/README.md:138-140` admits a free-text validate always sends `objections_accepted: []`. So the -0.5/objection, conf -0.1 challenge adjustment (M11-09) and Validate-time Skeptic (M8-05, M12-05 for Validate) are dead in real runs; they work only through the separate Challenge action, which was never run live.
- **No input rail at intake** (M12-03): orchestrator README line 138 "No M12 /rail/input call at intake". Endpoint exists in critic; gateway may screen separately (not traced here).
- **Discover results are not saved to M2** (orchestrator README), and `deep_search` in Discover never scouts.
- **Replicas on the actual dev cluster violate NFR-04.** `k8s/base` has gateway/verdict replicas 2 and HPA min 2, but `k8s/overlays/dev/kustomization.yaml` sets every service to `count: 1` and gateway HPA minReplicas 1. The kind cluster used for all evidence therefore never ran >= 2 replicas at rest (screenshot 25 shows 1 to 3 under load).
- **Nightly Eval does not run**: `Jenkinsfile:38` requires `EVAL_NIGHTLY=true`; MARKS row 13 admits it is skipped. M13-05 "nightly from Jenkins" and M14-06 "nightly eval vs baseline" are therefore wired but off.
- **No fine-tune data in repo**: `find` shows no train/eval JSONL, no GGUF; `jobs/finetune/runs/` has only `smoke.json`, `smoke_serving.json` (synthetic, Qwen2.5-1.5B). M10-02/03/11/12 not met.
- **Freshness/coverage (M6-05)** exists only in `services/agentops/.../drift.py`, not in KB; no real drift output committed.

## Requirement-by-requirement table

### A. Rules and process
| ID | Requirement | Status | Evidence / gap |
|---|---|---|---|
| R-01 | Group of 2, both commit | B | git authors: IfBilal 184, T361 129 (+ aliases 8BitNinja 73, Taimoor Shaukat 56) |
| R-02 | Both review each other's PRs | P | Bilal has not reviewed Taimoor's last six PRs (MARKS row 19); PR review counts not verifiable offline |
| R-03 | Both can explain system | BU | docs readable; not testable |
| R-04 | AI allowed, team responsible | B | docs/ai-usage-log.md exists |
| R-05 | AI-usage log | B | docs/ai-usage-log.md (REPORT says "in progress") |
| R-06 | Official APIs only | B | docs/data-sources.md, config/sources.yaml |
| R-07 | robots.txt and rate limits | B | M5 tests; Lobsters off |
| R-08 | No private data | B | eval/retrieval/test_snapshot_hygiene.py, #165 PII mask |
| R-09 | No committed keys | BU | security-sweep.md; MARKS says Groq/Kaggle keys pasted in chat, must be rotated |
| R-10 | Required tech used | P | GH, GHA, Jenkins, Docker, K8s, RAG, AgenticOps yes; fine-tuning only smoke |
| R-11 | Runs on K8s, one container/module | B | k8s/base/services (14), Jenkins deploy run 23 |

### B. User-facing
| ID | Requirement | Status | Evidence / gap |
|---|---|---|---|
| FR-U1a | Sign up, log in | B | docs/screenshots/12, layman-browser-test-2026-11-29.md |
| FR-U1b | Save/read/edit profile | B | 12-ui-profile.png, make smoke |
| FR-U1c | Profile changes recommendations | BU | profile version in cache key (libs/common/tests/test_cache_keys.py); no live demo |
| FR-U2a | Discover ranked list with verdicts | P | built (routes/discover.tsx, discover_nodes.py); returns zero ideas on shipped snapshot; never run live; screenshot 13 missing |
| FR-U2b | New ideas from gaps | P | logic built on fixtures; real data yields 0 gaps (finding a) |
| FR-U3 | Live view of agents/spend | B | extra-live-run-panel.png, RunPanel.tsx |
| FR-U4 | Deep-search cost approve/decline | BU | approval dialog + budget ledger tests; Discover deep_search never scouts; no live evidence |
| FR-U5a | Validate own idea | B | live PIVOT 53.0 and 60.0, docs/report/evidence/live-verdict-2026-11-28.json |
| FR-U5b | Clarifying questions only if needed | B | extra-clarifying-question.png |
| FR-U6 | Verdict card full | P | 14-ui-verdict-card.png; confidence unrounded; layman findings (leaked internal URL, raw card text) open |
| FR-U7 | What-would-make-GO v2 | BU | M11 whatif tested; UI slice 5; never run live; screenshot 16 missing; version not persisted (b) |
| FR-U8 | Challenge a claim | BU | critic /check + UI action; never run live; screenshot 15 missing |
| FR-U9 | History + compare | P | UI routes history.tsx, compare.tsx exist; no writer of verdicts to M2 so no verdict data (b) |
| FR-U10 | INSUFFICIENT EVIDENCE card | BU | UI variant tested in Vitest; not browser-tested; screenshot 17 missing |

### C. Modules
| ID | Requirement | Status | Evidence / gap |
|---|---|---|---|
| M1-01 | Single entrance via Ingress | B | k8s/base/ingress*.yaml, smoke |
| M1-02 | API address at runtime | B | runtime config.js (PROGRESS slice 1) |
| M1-03 | JWT login | B | gateway tests, smoke |
| M1-04 | Rate limits IP+user | B | services/gateway/tests/integration/test_redis_ratelimit.py |
| M1-05 | Input validation | B | gateway component tests |
| M1-06 | UI component tests | B | services/ui/tests (>=166 `it(` calls; "220" claim unverified) |
| M1-07 | Public endpoints incl. /metrics | BU | routes exist; per-endpoint list not traced |
| M1-08 | Gateway HPA | B | k8s/base/hpa.yaml, 25-hpa-scaling.png |
| M1-09 | UI reaches API only | B | k8s/base/netpol, scripts/netpol_test.sh |
| M2-01 | Postgres tables | B | services/profile/migrations |
| M2-02 | Redis cache with TTL | B | cache_keys, verdict cache |
| M2-03 | Alembic | B | migrations, make migrate |
| M2-04 | Cache keys with versions | B | libs/common/tests/test_cache_keys.py; orch key has p/r/w/e |
| M2-05 | Cache hits visible | P | UI cache badge in RunPanel.tsx, metric counters; no screenshot |
| M2-06 | Layered backend | B | import-linter in lint |
| M3-01 | Testable state machines | B | services/orchestrator/tests |
| M3-02 | 4 scorers parallel | B | validators; `concurrency.scorers` unused (README) |
| M3-03 | Retries/timeouts | B | orchestrator tests |
| M3-04 | Stop at budget, ask | P | atomic ledger tested; approval only for deep search |
| M3-05 | Step memoisation | B | memo (README) |
| M3-06 | Every decision traced | B | 18-trace.png, tracing tests |
| M3-07 | Debate up to 3 rounds | BU | services/orchestrator/tests/unit/test_orch_debate.py; never live |
| M4-01 | >=3 sources | B | 3 keyless sources in snapshot |
| M4-02 | CronJob + on demand | BU | k8s/base/cronjobs; no run evidence |
| M4-03 | Per-source limits/failures | B | scouts tests |
| M4-04 | Internet via M5 only | B | netpol test with negative control, 11-netpol-test.png |
| M4-05 | Official APIs first | B | HN, GitHub, SE APIs |
| M5-01..05 | Single exit, connectors, allow-list, limits, robots | B | services/tools/tests, README |
| M5-06 | Fetch cache | B | tools tests |
| M5-07 | Sanitiser | B | services/tools/tests/unit/test_sanitiser.py |
| M5-08 | NetworkPolicy | B | k8s/base/netpol/tools-internet.yaml |
| M5-09 | POST /fetch | B | tools tests |
| M5-10 | POST /llm | B | ADR-008, live Groq |
| M5-11 | Budgets in tool layer | B | tools tests |
| M6-01 | Searchable memory | B | services/kb |
| M6-02 | Hybrid + rerank | B | eval/results/retrieval-2026-11-29.json (hybrid+rerank best) |
| M6-03 | Filters date/source/niche | B | queries.yaml uses filters |
| M6-04 | Card ids for citations | B | evidence_id `card#cN` |
| M6-05 | Freshness and coverage tracking | P | only in agentops drift.py; not in KB, no real output |
| M6-06 | >=20 queries, CI gate | P | 27 queries + retrieval-gate job in pr-checks.yml; labels AI-assisted, no human review (queries.yaml `reviewed_by: []`) |
| M6-07 | POST /search | B | kb tests, live search |
| M6i-01 | Cards pipeline | B | jobs/ingestion/tests |
| M6i-02 | Idempotent | B | ingestion tests |
| M6i-03 | >=1,500 cards, >=3 sources | P | 1,387 (recomputed), 3 sources; 113 short |
| M6i-04 | ingestion_runs | BU | schema/tests; no run record shown |
| M6i-05 | Snapshot | B | data/snapshots/cards-20261127.jsonl.gz + manifest |
| M6i-06 | Source+URL per card | B | recomputed: fields present on all 1,387 |
| M7-01 | Named niches | BU | analyst tests on fixtures; "niches found" cell is `[MEASURE]` in REPORT |
| M7-02 | Rising/flat/saturated, niche_stats | BU | same |
| M7-03 | Gap list | P | built but 0 gaps on real data (a) |
| M7-04 | Features for scorers | B | live validate used them |
| M8-01 | Ideator/Gap Analyst/Skeptic debate | BU | ideation tests; not run on real data |
| M8-02 | <=3 rounds | BU | test_orch_debate.py |
| M8-03 | Ideas cite gap evidence | BU | discover_nodes.py:195 |
| M8-04 | Defeated ideas dropped | BU | tests only |
| M8-05 | Skeptic in Validate step 6 | N (effectively) | structured_idea never set; step never runs (finding) |
| M8-06 | Change texts for what-if | BU | ideation; not live |
| M9-01 | Four scorers parallel | B | live run |
| M9-02 | Own rubric/tools/schema | B | rubrics/*.yaml |
| M9-03 | Features + judgment | B | live trace |
| M9-04 | Evidence or abstain | B | live: 6/6 claims supported |
| M9-05 | Six dimensions | B | ADR-004, rubrics learning |
| M10-01 | Fine-tuned 1-3B LoRA | N | only smoke on synthetic data |
| M10-02 | >=300 examples | N | no training data in repo (PROGRESS: 0/0) |
| M10-03 | >=60 hand-checked | N | none; PROGRESS "never simulated" |
| M10-04 | 80/20 split by idea | P | code in jobs/finetune; no data |
| M10-05 | JSONL chat format | P | code only |
| M10-06 | Record settings | P | smoke.json settings; no real run |
| M10-07 | Merge/quantise | P | smoke Q4_K_M 935 MiB (synthetic) |
| M10-08 | /score,/health,/ready | B | services/scorer tests |
| M10-09 | Weights not in git | B | no gguf in tree |
| M10-10 | Validate, retry, fallback, log | B | scorer tests, live fallback test |
| M10-11 | base/ft/hosted comparison | N | REPORT cells all `[MEASURE]`; compare.py exists |
| M10-12 | A case where FT didn't help | N | REPORT `[MEASURE]` |
| M10t-01 | Data/scripts/commands in repo | P | scripts yes, data no |
| M10-13 | K8s requests from measurements | P | eval/results/resources-2026-11-28.json; scorer not measured with real model |
| M11-01..03 | No LLM, deterministic, ConfigMap rules | B | config/verdict.yaml, golden vectors |
| M11-04 | Unit tests every gate/edge | B | services/verdict/tests/unit (24 vectors, 99% cov claim not re-run) |
| M11-05..08 | Gates, score, confidence, GO/PIVOT/NO-GO | B | eval/verdict/test_vectors.json, live PIVOT/gate NO-GO |
| M11-09 | Challenge adjustments | P | engine implements; never applied in Validate (skeptic dead) |
| M11-10 | Sensitivity/BORDERLINE | B | test_sensitivity.py |
| M11-11 | What-would-make-GO | B | test_whatif.py |
| M11-12 | /verdict, /whatif | B | routes |
| M11-13 | Verdict JSON per Guide | B | schemas/ drift test |
| M12-01 | Claim check | B | live 6/6, #127 |
| M12-02 | Injection defence | B | sanitiser + rails |
| M12-03 | Input rail | P | endpoint built; not called at intake (orch README) |
| M12-04 | Approval above budget | P | see M3-04 |
| M12-05 | Keep evidence-backed objections | P | Discover only; Validate dead |
| M12-06 | Check card before display | BU | critic judge call in trace |
| M13-01 | Tracing per run | B | 18-trace.png |
| M13-02 | Replay | B | `make replay`, #94; replays pure M11 only, not "recorded tool results" for whole run |
| M13-03 | Budgets | B | config/budgets.yaml, ledger |
| M13-04 | Prompt/rubric registry | B | registry.lock.json, CI `registry` job |
| M13-05 | Eval harness + nightly Job | P | jobs/evaluation; Job k8s/jobs/eval.yaml; nightly off; no real run |
| M13-06 | Drift reports | P | drift.py built; no real report, screenshot 20 missing |
| M13-07 | Dashboard | P | k8s/dashboards/idea-validator.json + libs/common/tests/test_dashboard.py; no screenshot (19) |
| M13-08 | Behaviour tests, recorded | BU | tests in jobs/evaluation; not reported in REPORT (`[MEASURE]`) |
| M13-09 | POST /trace, GET trace | B | agentops tests, trace page |
| M14-01 | Protected main | B | 01-protected-main.png |
| M14-02 | Issue per task | BU | not verifiable offline |
| M14-03 | Conventional commits | B | commitlint job (6 PRs failed it, 05-gha-failing.png) |
| M14-04 | Merge-conflict PR | B | 03-merge-conflict-pr.png (PR #140) |
| M14-05 | GHA required checks | B | pr-checks.yml: lint-type, unit, integration, retrieval-gate, docker, ui, manifests, security, registry, commitlint |
| M14-06 | Jenkins incl. nightly eval | P | runs 8-23 evidence; nightly Eval off |
| M14-07 | Jenkins in container w/ creds | B | jenkins/casc.yaml, ADR-012 |
| M14-08 | Image per module hardened | B | 16 Dockerfiles (14 services + 2 jobs); image scan in CI |
| M14-09 | RollingUpdate, rollout, rollback | B | 09/10 screenshots, maxUnavailable 0 |
| M14-10 | compose dev, .env.example, README | B | docker-compose.yml, .env.example; README commands all map to Makefile targets |
| M14-11 | CNI enforcing netpol | B | Calico, make netpol-test |

### D. Data formats
| ID | Requirement | Status | Evidence / gap |
|---|---|---|---|
| DF-01 | JSON schemas once | B | schemas/*.schema.json + drift test |
| DF-02 | Idea card fields | P | snapshot has id,name,summary,problem,customer,niche_tags,stage,funding_usd,source,url,published_at,fetched_at,text + extras; `stage` is "unknown" on all 1,387 cards |
| DF-03 | Profile fields | B | schemas |
| DF-04 | Evidence item | B | schemas |
| DF-05 | Dimension score | B | schemas |
| DF-06 | Verdict | B | schemas, live-verdict json |
| DF-07 | Trace | B | schemas |
| DF-08 | Rubric files | B | 12 rubric files (v1+v2 x 6) |

### E. Non-functional
| ID | Requirement | Status | Evidence / gap |
|---|---|---|---|
| NFR-01 | Explainable | B | trace + evidence ids |
| NFR-02 | Deterministic M11 | B | golden vectors |
| NFR-03 | Timeouts/retries/breaker | BU | libs/common/http.py; breaker evidence not located |
| NFR-04 | >=2 replicas, rolling | P | base yes, dev overlay forces 1 (finding) |
| NFR-05 | Perf targets | P | search "6 s per call under load" (MARKS) vs target p95 < 500 ms: MISSED; hit <1 s and miss p95 < 60 s unmeasured |
| NFR-06 | Budgets, cost/verdict | P | budgets.yaml; cost per verdict ~15k tokens; dashboard not shown |
| NFR-07 | Security | B | docs/report/security-sweep.md; 1 high + 5 medium audited |
| NFR-08 | Privacy | B | snapshot hygiene test |
| NFR-09 | Observability | B | /metrics, JSON logs |
| NFR-10 | Portability | BU | docs/FRESH_CLONE_TEST.md, scripts/fresh_clone_check.sh |
| NFR-11 | Maintainability | B | ruff, mypy, import-linter in CI |
| NFR-12 | Recorded-response testability | B | behaviour tests |
| NFR-13 | Configurability | B | config/*.yaml |
| NFR-14 | Reproducibility | P | image tags = SHA yes; fine-tune seeds/splits no real data |
| NFR-15 | Accessibility | P | semantic HTML, colour+text; MARKS: no screen-reader pass |

### Graded deliverables (docs/harness/23)
| Deliverable | Status | Evidence / gap |
|---|---|---|
| Repo (code, Dockerfiles, workflows, Jenkinsfile, k8s, finetune data+scripts, rubrics, eval, README) | P | all present except fine-tune data; public-visibility claim relies on 04-gha-green.png |
| Report PDF <= 10 pages | N | only REPORT.md draft, 40 `[MEASURE]` tokens (21 lines); no PDF; page count unknown |
| Report section 3 tuning before/after confusion matrices | N | all `[MEASURE]`; harness built, no run |
| Report section 5 comparison + failure case | N | `[MEASURE]` |
| Screenshots (22) | P | 14 numbered + 25 + 3 extras = 18 PNGs present; missing 13,15,16,17,19,20,21,22 |
| Merge-conflict PR | B | 03 |
| Green + failing GHA and Jenkins | B | 04-07 (06/07 are terminal summaries, not Jenkins pages) |
| AI-usage log | B | docs/ai-usage-log.md |
| >=3 ADRs | B | ADR-001..012 |
| Signed contribution table | N | docs/contribution.md "not started" for signatures |
| >=40 labelled verdicts, >=10/class | P | 74 recomputed: GO 10, PIVOT 16, NO-GO 36, INSUFFICIENT 12 ok; one human labeller + one AI (kappa 0.2675 recomputed vs 0.268 claimed OK) |

## Contradictions (repo contradicts its own docs)

1. **Retrieval numbers in three states.** PROGRESS.md:15 and MARKS_TABLE row 5 say "0.599 / 0.818, 24 queries". `eval/retrieval/baseline.json` (re-baselined 2026-11-29) says 27 queries, hybrid+rerank Recall@5 0.6058, MRR 0.8374. REPORT.md section 4 states 24 queries/0.599/0.818 in one paragraph and 27 queries/0.606/0.837 in the table beneath, and cites `retrieval-2026-11-28.json` (0.5982/0.8588, 24 queries) as "latest" though `retrieval-2026-11-29.json` exists.
2. **PROGRESS.md "Last green main commit: merge of #151"; "fixes are PRs #156 and #157 (open)"**: main HEAD is merge of #166. Stale.
3. **REPORT A.2 "M6 partial (seed and measurement missing)"** contradicts REPORT section 4 (seed done, 27-query measurement shown). **"M7 built on fixtures"** vs MARKS claim niches ok. **REPORT A.3 "Screenshots: not started"** vs 18 PNGs in docs/screenshots.
4. **MARKS row 18 "24 [MEASURE] cells (43 occurrences)"**; recount: 40 occurrences of the word (39 bracketed tokens) on 21 lines.
5. **MARKS row 11 "HPA scaling and rollout/rollback evidence (docs/report/evidence)"**: that folder holds only jenkins runs, layman test, live-verdict json; the evidence is in docs/screenshots (09, 10, 25).
6. **MARKS row 3 DONE "Validate workflow end to end"** while History/Compare cannot show a verdict (nothing persists it, finding b) and Skeptic step is dead. DONE should be PARTIAL. Also Phase checklist in PROGRESS marks Phase 6 Discover and Phase 7 UI as fully green, yet Discover yields zero ideas on the committed data and screenshots 13/15-17 are missing.
7. **MARKS row 1 "none known"** for the engine while M11-09 challenge penalty never reaches a real Validate run.
8. **Contribution counts (REPORT A.3)**: "IfBilal 167 + 53 merges; T361 146 across three identities; 115 merged PRs". `git log` on this checkout: IfBilal 184, T361 129, 8BitNinja 73, Taimoor Shaukat 56 (T361 identities total 258), 126 "Merge pull request" commits. Not reproducible; may be a different date/ref. PR count itself cannot be verified here.
9. **PROGRESS "5,700 tests" / "5,745 passed"**: `pytest --collect-only` collects 5,916 items here; docs understate or are stale. "220 Vitest tests": node_modules absent, grep finds ~166 `it(` calls (it.each excluded), unverified.
10. **PROGRESS "Fine-tune examples 0/0 (waits for the KB snapshot)"**: snapshot exists since 2026-11-27; the blocker is human review, not the snapshot. And "Kaggle kernel queued" is unverifiable from the repo (MARKS says run is not done).
11. **README "build and push the 14 images"**: 14 service images plus jobs/ingestion and jobs/evaluation Dockerfiles = 16 Dockerfiles; count depends on what `make images` builds (not run).
12. **README Repository layout** says "docs/source/ ... Project.pdf" (exists) but MARKS says no marks scheme in repo, so MARKS_TABLE has no weights: the task brief's "course marks" table is a traceability table, not marks. "About 80% done" is an effort-weighted guess, not computed (9 DONE / 7 PARTIAL / 3 OPEN recount is correct).
13. **26_REQUIREMENTS_TRACEABILITY_MATRIX.md has 0 ticked boxes** (173 lines); the doc 23 deliverables checklist is also all unticked; MARKS says so ("skeleton"), but PROGRESS gate log says phases green.
14. **README "Both review each other's PRs"** (step 5) vs MARKS row 19: Bilal unreviewed last six PRs.
15. **NFR-05 search p95 < 500 ms** in requirements vs MARKS row 6 DONE "6 s per call": marked DONE while the target is missed 12x.
16. **Replicas**: docs/harness/16 and README imply >= 2 replicas; dev overlay deploys 1.

## Dead or misleading docs

- `docs/harness/26_REQUIREMENTS_TRACEABILITY_MATRIX.md`: never filled; misleading as a status source.
- `docs/report/SCREENSHOTS_CHECKLIST.md` (Status column empty) duplicates `docs/screenshots/CHECKLIST.md` (up to date). Two checklists, one stale.
- PROGRESS.md "Current task plan" (subagents, "Dev B order", three recurring jobs, "usage limit resets 17:10 PKT") and "Blocked" items "Fix pr-checks.yml", "GitHub token; Reddit/Product Hunt credentials", "Decide which laptop hosts kind" are stale.
- PROGRESS Completed-tasks table still carries "in review/open/this PR" states for PRs merged long ago (#15, #22, #23).
- `services/orchestrator/README.md` "Spec deviations": says M2 version endpoints "assumed shapes; M2 has not built them yet" (they exist), "no M8 /skeptic" (exists). Partly stale, but the "free-text validate sends empty objections" statement is still true.
- `eval/retrieval/queries.yaml` header says "A human reviews it in the PR (Bilal)": no human review recorded (`reviewed_by: []`).
- REPORT.md is a draft with `[MEASURE]` placeholders and a "Draft rules" banner; it must not be submitted as is.

## Not checked

- Live cluster, Jenkins, GitHub (PR counts, reviews, branch protection, repo public), no kubectl, no network, no LLM.
- Whether `make images` builds 14 or 16 images; did not run any make target.
- Vitest run (node_modules absent) and pytest pass/fail (only `--collect-only`: 5,916 items collected).
- 99% M11 coverage, 24 golden-vector count (did not recount test_vectors.json).
- Gateway-side input screening (may cover M12-03 independently of the critic rail).
- NFR-03 circuit breaker presence, M4-02 CronJob runs, report page count / PDF.
- Screenshot content (only filenames checked), CHECKLIST claims about how each was taken.
- Whether the PR #167 branch fixes (b); only main was read.

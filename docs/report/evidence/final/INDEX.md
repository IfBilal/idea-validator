# Proof index (PDF sections 2, 4 to 6 and Guide 7 to 9)

## Proof run of 2026-12-06 (Bilal's laptop, newer than everything below)

Run by Claude Code (an AI) for Bilal; no human has re-checked these rows. Cluster: one-node kind, built from a clean
checkout of `main`: tag `1b1f69f`, then all services at `7dea7ed`; later single services were replaced for fixes
(`tools` at the #361 fix, `ui` at a local merge of the #362 and #363 branches). Local scorer off, `ingest-raw` suspended,
knowledge base 2,850 cards. Only a Groq key was set. Paths are relative to this folder.

| Item | Status | File | What it does not show |
|---|---|---|---|
| Cluster from scratch: 14 services, smoke, network policy | shown | outputs/cluster-1b1f69f-up.txt, outputs/cluster-7dea7ed-up.txt | a second machine; Jenkins (not run) |
| 10 validations back to back on one pinned model (`gpt-oss-120b`, no fallback) | **8 of 10 ok**, 2 `scorer_error` (daily limit); 7 INSUFFICIENT_EVIDENCE, 1 PIVOT; 12 of 48 dimensions scored on ok rows | `eval/results/proof10-1b1f69f-gptoss120b-2026-12-06.rows.jsonl` | 10 of 10 |
| Repeat of 10 PIVOT items of the 74-idea run (same model) | 7 of 10 identical; **2 became GO (one agrees with the human label, one is a false GO)**; none confirmed | handread-2026-12-06.md, `eval/results/repeat-pivots-2026-12-06/` | a third run |
| Repeat of the PIVOT (D016) on the same model | **did not repeat** (INSUFFICIENT_EVIDENCE) | handread-2026-12-06.md, cards/ | any confirmed GO or PIVOT |
| D021, D022 on `main` | no result (rate limited) | `eval/results/repeat1-7dea7ed-2026-12-06.rows.jsonl` | |
| U1 sign up, profile | shown; a Save bug was found and fixed (#360) | screens-2026-12-06/u1-profile.png | that a changed profile changes a later recommendation |
| U2 Discover | shown (second attempt, scorer on Gemini first): 2 ideas proposed from gaps, scored in about 50 s, 1 dropped by the skeptic; both ended INSUFFICIENT_EVIDENCE (no evidence for 3 dimensions each). The first attempt scored nothing: calls queued behind a token window (fixed in #366) | screens-2026-12-06/u2-discover-live.png, u2-discover-result.png | a Discover idea with a GO or PIVOT; the effect of a changed profile on the ranking |
| U3 live run, trace | shown | screens-2026-12-06/u3-live.png, u-trace.png | |
| U4 approval of a deep search | **not shown and practically unreachable**: a deeper search is offered only under 3 sources or 2 platforms, which this corpus does not produce; at default budgets the estimate (0.016 USD) is also under the approval threshold (0.05) | component tests only | a live approval |
| U5 clarifying question | not seen in today's runs | `docs/screenshots/extra-clarifying-question.png` (earlier) | on this tag |
| U6 verdict card | shown: PIVOT (unconfirmed) and NO-GO from the hours gate | screens-2026-12-06/u6-card-pivot-d016.png, nogo-card.png | a GO |
| U7 what-if gives version 2 | shown; the hours what-if was found to be ineffective and removed (#362) | screens-2026-12-06/u7-versions.png, u7-v2-card.png | a what-if that changes a verdict |
| U8 challenge a claim | shown on a saved card (needs #363): claim defended, verdict unchanged | screens-2026-12-06/u8-saved-pivot-card.png, u8-challenge-done.png | a successful challenge; the defended claim contains an absence statement |
| U9 history and compare | shown | screens-2026-12-06/u9-history.png, u9-compare.png | |
| U10 why there is no score | shown live: scoring failed, and claim removed | screens-2026-12-06/u10-scoring-failed-live.png, u10-claim-removed-live.png | |
| lint, typecheck, verdict tests, 6,076 tests, 314 UI tests, retrieval gate | shown (exit 0, on `1b1f69f`) | outputs/tests-1b1f69f.txt | |
| Fresh clone of `main` from GitHub | shown (exit 0) | outputs/fresh-clone-1b1f69f.txt | compose, kubeconform, kube-linter skipped (not installed) |
| Search latency, idle cluster | hybrid+rerank p95 164 ms | outputs/search-latency-1b1f69f.json | under load |
| Resources under load, HPA 2 to 4 | shown | outputs/resources-1b1f69f.txt, outputs/hpa-1b1f69f.txt | |
| Seed run twice, no duplicates | shown (0 added, 2,837 unchanged) | outputs/seed-rerun-1b1f69f.txt | |
| `rollout undo` after a bad image | shown | outputs/rollout-undo-1b1f69f.txt | |
| Drift report Job, CronJobs | shown (no flags: no drift data yet) | outputs/drift-report-1b1f69f.txt | |
| 74-idea run on one pinned model (`gemini-3.1-flash-lite`, tag `7e0c101`) | **74 of 74 valid**; agreement 33.8% (25 of 74), kappa 0.08, always-NO-GO 48.6%, GO recall 0 of 10 (never GO; "0 false GO" is vacuous), full metrics in eval-metrics-2026-12-06.md; several free-tier accounts used (exception in `docs/provider-keys.md`); tuner proposal T_no 60 not applied | `eval/results/run74-flashlite-2026-12-06/` | an after-run; a run on a stronger model |
| Fine-tuned model (v1) as the live first-choice scorer | **shown in the proof run, partly**: 199 of 270 scorer calls answered by `scorer-lora@v1`, rest by hosted fallback; 45 labelled ideas, agreement 21/45 (46.7%), Gemini alone 19/45, always NO-GO 23/45; never GO; switched on by `kubectl set env`, not in git | `eval/results/run74-localfirst-2026-12-06/`, `eval-metrics-localfirst-2026-12-06.md` | not retrained; not shown better than hosted; only the first 45 of 74 ideas |

Bugs found by this run and fixed: profile Save lost the click (#360); M5 answered 502 without trying when optional keys
were unset (#361); the hours what-if could not change hours (#362); saved cards offered no challenge or what-if (#363).

## Earlier index (2026-12-05, Taimoor's cluster)

One reader (Taimoor's agent). Tag on the cluster: **a92f244** (main + #325 + #328; all 14 deployments; config from git through `scripts/deploy.sh`; no Kaggle tunnel, no hand-patched ConfigMap). Status words: **shown** (a file or screenshot from this tag), **fails** (tried, did not work), **not tried**. The last column says what the evidence does not show. Rows are updated as steps finish; a row with no file is not shown.

## User features (PDF section 2), in the browser on the cluster

| ID | Status | Tag | File | Not verified |
|---|---|---|---|---|
| U1 sign up, log in, save profile | shown | a92f244 | screens/u1-profile.png | that a changed profile changes a later recommendation (not tried) |
| U2 Discover (ranked ideas) | **fails today** | a92f244 | see notes in #279 | with a niche that has no gap the run ends with a reason (fixed, in #328); with gaps the run hit the free-tier cap (HTTP 429) and a 250,000-token budget was passed at 300,000 tokens for three ideas; to be re-run after the quota reset |
| U3 live run (agent, tool calls, spend) | shown | a92f244 | screens/u3-live-run.png | every step label was "Coordinating the run": now folded to one line with a count |
| U4 approval of an expensive deep search | not tried | | | |
| U5 clarifying questions | not tried | | | |
| U6 verdict card (gates, six scores with quotes, evidence links) | shown for NO-GO and INSUFFICIENT_EVIDENCE | a92f244 | screens/v-nogo-hours.png, screens/insufficient-new-sections.png | a GO or PIVOT from live data is **unconfirmed**: see the first limit below. Saved cards of the branch builds (not merged): outputs/card-D021-GO.json, card-D008-PIVOT.json, card-D022-PIVOT.json |
| U7 what-if gives version 2 | shown | a92f244 | screens/u7-whatif-v2.png | before the fix of #328 a what-if version had no verdict row: History said "No verdict yet" and opening it returned HTTP 502 |
| U8 challenge a claim | not tried | | | the button only exists on a settled card with a scored claim, on the Validate page |
| U9 history and compare | shown | a92f244 | screens/u-history-2.png, screens/u9-compare.png | compare of a version made before the fix shows "No verdict yet" (test data) |
| U10 INSUFFICIENT_EVIDENCE says why | shown | a92f244 | screens/insufficient-new-sections.png | the three causes (no evidence, claim removed, model failed) are shown in component tests, only the first two on the live card |

## INSUFFICIENT_EVIDENCE causes (issue #274 acceptance)

Every screenshot below was **rendered by the real UI (built app, Playwright) from a fixture, not from a live run**. The API answers were faked by route interception; no model was called. The fixtures are copies of `services/ui/tests/fixtures/m11_insufficient_risk_abstained.json` with only `abstention_causes` and the `reasons` line changed (the "What was missing" list still shows the original text). Tests: `services/ui/tests/insufficient-causes.test.tsx` (same fixtures).

| Cause | Screenshot (1280 px) | Screenshot (390 px) | Fixture |
|---|---|---|---|
| no evidence found | screens/insufficient-cause-no_evidence.png | screens/insufficient-cause-no_evidence-390.png | screens-fixtures/card-no_evidence.json |
| claim removed by the claim check | screens/insufficient-cause-claim_removed.png | screens/insufficient-cause-claim_removed-390.png | screens-fixtures/card-claim_removed.json |
| scoring failed (model failed or rate limited) | screens/insufficient-cause-scoring_failed.png | screens/insufficient-cause-scoring_failed-390.png | screens-fixtures/card-scoring_failed.json |
| run could not start (service busy / quota): the Validate page, not a card | screens/insufficient-cause-busy.png | screens/insufficient-cause-busy-390.png | screens-fixtures/validate-busy-429.json |

Not shown: the critic's reason (`detail`) for a removed claim is in the card JSON but the UI does not print it.

## Engine, platform and operations (PDF sections 4 to 6, Guide 7 to 9)

| Item | Status | Tag | File | Not verified |
|---|---|---|---|---|
| Worked example 70.5 GO BORDERLINE, what-if 73.5 STABLE, and PIVOT cases, POSTed to the live M11 | shown | a92f244 | outputs/worked-example.txt | |
| `make test-verdict` | shown (exit 0) | a92f244 | outputs/test-verdict.txt | |
| `make netpol-test` | shown (pass) | a92f244 | outputs/netpol-test.txt | |
| `make test-retrieval` | shown (exit 0) | a92f244 | outputs/test-retrieval.txt | it indexes the committed snapshot, not the live corpus |
| `make replay RUN=<id>` | shown (REPRODUCED) | a92f244 | outputs/replay.txt | |
| Trace of a run | shown | a92f244 | screens/trace.png | |
| `kubectl get pods`, rollout history | shown | a92f244 | outputs/kubectl-get-pods.txt, outputs/rollout-history.txt | `rollout undo` not run on this tag |
| Smoke test | shown (pass) | a92f244 | outputs/smoke-a92f244.txt | |
| Fresh clone of the PR #330 branch from GitHub (clone, sync, lint, typecheck, unit tests, verdict tests, schema drift, k8s generation, compose config, kustomize, kubeconform) | shown (exit 0) | feat/card-related-items-2 | outputs/fresh-clone-pr330-branch.txt | kube-linter not installed (skipped); a clone of main after the merges, and the README-only walkthrough, are not run |
| `make eval`, dashboard and drift report, CronJobs, ingestion rerun, resources, load test, Jenkins runs, GitHub Actions runs | not tried | | | |

## Known limits stated plainly

- **Unconfirmed, likely over-generous.** On tag a92f244 (main) no run produced a GO or a PIVOT. On the branch builds of #331 (policy source) and #332 (softwarerecs), one pass over the 26 dev ideas gave 1 GO (D021), 2 PIVOT (D008, D022), 12 NO-GO, 11 INSUFFICIENT_EVIDENCE with 39 of 156 dimensions scored (16 of 26 rows fell back to gemini-flash, 2 were scorer errors; files outputs/dev8-policy-softwarerecs.rows.jsonl, root-cause-audit-2026-12-05.md). Weak points of the D021 GO (Bilal's read of the card): risk 5.0 rests on one sentence saying users can see and revoke the notification permission, which is not evidence of no concern; feasibility 4.0 cites an operations-notification tool, not a habit tracker; three of five scores have confidence 0.27 to 0.30; competition 4.0 sits beside three habit-tracker cards and a differentiation reason that says nearly identical; every score came from a fallback model; one run per idea at the time. A human would likely not call this a GO. It becomes a result only after two repeat runs on one pinned model and a second hand read of every quote (not done at the time of writing). Not on main until Bilal reviews #331 and #332. U2 Discover still fails (see its row). **Update 2026-12-05 evening:** the demand quotes of the D021 GO and of the D008 and D022 PIVOT came from Stack Exchange `softwarerecs` cards (PR #338), which were **tried and rejected** (retrieval gate: hybrid+rerank Recall@5 0.4653 with 53 AI grades, 0.424 with the old labels, against a floor of 0.586; vector Recall@5 0.472 to 0.320, vector MRR@10 0.698 to 0.539) and deleted. The corpus is cards-20261201 plus the 14 policy pages (2,850 cards). So those cards are **not a result of main**: on main the demand dimension still has little evidence and no GO or PIVOT is shown.
- Absence claims ("no competitor", "no concern") are accepted with any quote.
- Free-tier model quotas end after a few validations a day.

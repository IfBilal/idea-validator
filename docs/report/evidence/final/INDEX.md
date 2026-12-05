# Proof index (PDF sections 2, 4 to 6 and Guide 7 to 9)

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

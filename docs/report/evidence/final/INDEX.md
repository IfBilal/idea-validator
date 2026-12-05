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
| U6 verdict card (gates, six scores with quotes, evidence links) | shown | a92f244; GO and PIVOT cards on a75fd08 + 22e8082 + 240717a (PRs #331, #332, not merged) | screens/v-nogo-hours.png, screens/insufficient-new-sections.png; outputs/card-D021-GO.json (GO 73.1), outputs/card-D008-PIVOT.json, outputs/card-D022-PIVOT.json, outputs/card-D019-NOGO.json | the GO and PIVOT cards are saved JSON from runs on branch builds; no screenshot of them yet; the GO is a habit tracker with differentiation 2.0 and risk 5.0 from one policy quote, scored by a fallback model (gemini-flash) |
| U7 what-if gives version 2 | shown | a92f244 | screens/u7-whatif-v2.png | before the fix of #328 a what-if version had no verdict row: History said "No verdict yet" and opening it returned HTTP 502 |
| U8 challenge a claim | not tried | | | the button only exists on a settled card with a scored claim, on the Validate page |
| U9 history and compare | shown | a92f244 | screens/u-history-2.png, screens/u9-compare.png | compare of a version made before the fix shows "No verdict yet" (test data) |
| U10 INSUFFICIENT_EVIDENCE says why | shown | a92f244 | screens/insufficient-new-sections.png | the three causes (no evidence, claim removed, model failed) are shown in component tests, only the first two on the live card |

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

- On tag a92f244 (main) no run produced a GO or a PIVOT: risk had no citable evidence (scored on 1 of 78 idea-runs). On the branch builds of #331 (policy source for risk) and #332 (softwarerecs for demand) the 26 dev ideas gave 1 GO (D021, in two separate runs), 2 PIVOT (D008, D022), 12 NO-GO, 11 INSUFFICIENT_EVIDENCE, with 39 of 156 dimensions scored (25%; 16 of the 26 rows fell back to gemini-flash, 2 were scorer errors). Files: outputs/dev8-policy-softwarerecs.rows.jsonl, root-cause-audit-2026-12-05.md. Not on main until Bilal reviews #331 and #332. U2 Discover still fails (see its row).
- Absence claims ("no competitor", "no concern") are accepted with any quote.
- Free-tier model quotas end after a few validations a day.

# Screenshot checklist (Description §6.3): one-line caption each. Save as PNG here with the listed file name.
| # | Screenshot | File | Phase | Done |
|---|---|---|---|---|
| 1 | Protected main (branch rules) | 01-protected-main.png | P0/P1 | ☑ 2026-11-30 (retaken from the admin settings page: rule for `main` with 1 required approval, stale approvals dismissed, and the required status checks list) |
| 2 | A pull request with required checks | 02-pr-required-checks.png | P1 | ☑ 2026-11-30 (retaken on PR #229: "All checks have passed, 24 successful checks", each labelled Required, and "Merging is blocked" until 1 approving review) |
| 3 | The merge-conflict pull request (conflict + resolution) | 03-merge-conflict-pr.png | P1 | ☑ 2026-11-29 (PR #140: conflict with main, resolved by merge commits, stale review dismissed, re-approved) |
| 4 | Green GitHub Actions run | 04-gha-green.png | P1+ | ☑ 2026-11-29 |
| 5 | Failing GitHub Actions run | 05-gha-failing.png | P11 | ☑ 2026-11-29 (commitlint failures, fixed by rebuilding the PRs) |
| 6 | Green Jenkins run | 06-jenkins-green.png | P1+ | ☑ 2026-11-29 (build summary from the console, see note) |
| 7 | Failing Jenkins run | 07-jenkins-failing.png | P11 | ☑ 2026-11-29 (run 7, build summary from the console, see note) |
| 8 | All pods running (`kubectl get pods -n idea-validator`) | 08-pods-running.png | P11 (final) | ☑ 2026-11-29 |
| 9 | A rollout (`kubectl rollout status` + history) | 09-rollout.png | P11 | ☑ 2026-11-29 (a bad image: ErrImagePull, rollout times out, old pod keeps serving) |
| 10 | A rollback (`kubectl rollout undo`) | 10-rollback.png | P11 | ☑ 2026-11-29 |
| 11 | NetworkPolicy test (non-M5 fails, M5 succeeds) | 11-netpol-test.png | P1/P11 | ☑ 2026-11-29 |
| 12 | UI: profile | 12-ui-profile.png | P7 | ☑ 2026-11-29 |
| 13 | UI: Discover results | 13-ui-discover.png | P7 | ☑ 2026-11-29 (live Discover on 2,836 cards, one-platform gaps, ADR-014: two ideas, both NOT ENOUGH EVIDENCE because the scorers timed out under free-tier load (429), one idea dropped by the skeptic; the Open card link of a Discover idea fails validation, found here) |
| 14 | UI: verdict card | 14-ui-verdict-card.png | P7 | ☑ 2026-11-29 |
| 15 | UI: challenge | 15-ui-challenge.png | P7 | ☑ 2026-11-30 (a live NO-GO card with Challenge buttons and a claim struck through as "Removed after a challenge"; 15b-ui-challenge-outcome.png shows a Challenge on a claim ending "Defended: the claim stays and the verdict is unchanged") |
| 16 | UI: what-if version 2 | 16-ui-whatif-v2.png | P7 | ☑ 2026-11-30 (Try your own change created v2 from v1: "Verdict: NO-GO to INSUFFICIENT_EVIDENCE (changed)"; the v2 abstains because its scoring ran into free-tier throttling, which the card says) |
| 17 | UI: INSUFFICIENT EVIDENCE | 17-ui-insufficient-evidence.png | P7 | ☑ 2026-11-29 (an idea with no real evidence: all six dimensions abstained; the card says the scorers timed out after 240 s, so it shows the abstention path, not the evidence-gate path) |
| 18 | A trace | 18-trace.png | P9 | ☑ 2026-11-29 |
| 19 | The dashboard | 19-dashboard.png | P9 | ☑ 2026-11-29 (agentops.dashboard on 92 real runs; the "probe" agent rows are my own diagnostic calls) |
| 20 | A drift report | 20-drift-report.png | P9 | ☑ 2026-11-29 (drift CronJob run once on the cluster; flags verdict_shift, TVD 0.60) |
| 21 | The retrieval result | 21-retrieval-result.png | P3 | ☑ 2026-11-29 (27 queries, four modes, gate pass, 18 tests) |
| 22 | The fine-tuning comparison | 22-finetune-comparison.png, 22b-finetune-comparison-3way.png, 22c-finetune-comparison-heldout.png | P8 | ☑ 2026-11-29 (Kaggle run, PROVISIONAL, vs teacher); 22b ☑ 2026-12-02 (base, fine-tuned and hosted on the 60 hand-checked rows, which are training rows of the fine-tuned model); 22c ☑ 2026-12-03 (60 held-out rows, no training ideas) |
Extra (nice for report): approval dialog, live run panel (done: extra-live-run-panel.png, extra-clarifying-question.png, extra-validate-form.png), HPA scaling (done: 25-hpa-scaling.png), Grafana cost panel.
Blur any token/secret before committing.

How 08, 09, 10, 11 and 25 were taken (2026-11-29): each command ran in its own terminal window on the kind cluster and the
screenshot is of that window only (gnome-screenshot, taken from inside the window right after the command ended), so nothing
else on the desktop is in the image. 09 and 10 are a real bad release (`ui` set to a tag that does not exist) and the
`kubectl rollout undo` that fixed it; the old pod served throughout. 25 is 16 load workers for 130 s through the ingress: CPU
rose to 177% of the 70% target and the gateway went from 1 to 3 replicas (a 4th was starting).

Screenshots 6 and 7: this Jenkins has no pipeline stage-view plugin, so there is no stage grid to capture. They show a build
summary produced from the real console log through the Jenkins API (stage markers, smoke result, error, rollback line), in a
terminal window: run 23 (green, on a tree identical to main) and run 7 (failed at Deploy on an all-digit image tag, fixed in #123).
A capture of the Jenkins web page itself, signed in, is still open if the report wants it.

Screenshots 1 to 5 (2026-11-29) are real browser captures of the public GitHub pages of this repository (it is public, so no sign-in was needed), taken with Playwright. The branch protection settings page needs repository admin rights, so 01 shows the Branches page where `main` carries the protection shield.

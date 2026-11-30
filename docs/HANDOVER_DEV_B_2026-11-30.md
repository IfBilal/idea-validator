# Handover from Dev B (Bilal) to Dev A (Taimoor), 2026-11-30

Read this after `docs/HANDOVER_FINAL.md` (yours) and `docs/HANDOFF_2026-11-29.md`. Everything Dev B can do from code
is merged. What is left needs your cluster laptop, a second human, credentials or a signature. No open PR is waiting
on anyone: check `gh pr list --state open` first.

## 1. State of main (what Dev B finished)
- Every Dev B module is built, tested and merged: M11 verdict engine (golden vectors, no model touches a verdict),
  M2, M1 gateway, M3 orchestrator, M9, M8, M7, M12, M13 evaluation.
- **Validate step 6 is now real (#207):** the Skeptic runs for a typed idea (M8 `TypedIdea`: reference, title, summary).
  Discover children and what-if versions skip it. It adds one LLM call per Validate. The verdict-guardian review was clean.
- Fixed from your findings: the critic step timeout is 60 s (#211), the gateway returns the stored card (#209), the
  prompt versions the services load match `config/prompts.yaml` (#184, #187), the Discover link and My ideas page
  (#206, #208, #210).
- Decisions recorded as ADRs: **ADR-013** keeps the live thresholds at `t1`/`w1` (the proxy proposal t2/w2 is on file, not
  applied); **ADR-014** accepted by Bilal (Discover uses 1 platform per gap on the dev cluster only, default 2; the
  assignment PDFs set no gap platform count, the 2-platform rule that is the instructor's is the verdict evidence gate).
- Labelled set: 74 items, final verdicts are Bilal's human labels; the second column is an AI (33 agree, 41 differ,
  Bilal's label decides). Never describe it as two human labellers.

## 2. What is on you (needs your cluster laptop), in order
1. **Deploy main and check the new code live** (Jenkins polls `tmp/cluster2`; push or merge main there as you did). Run one
   Validate and look for: a `skeptic` step in the run panel and trace; a `/check` that does not time out; History and
   My ideas listing the idea. The Skeptic costs one more call per run: run one flow at a time on the free tier.
2. **Challenge live proof and screenshots 15 and 16** (the last two missing). Challenge needs a saved card with claims;
   #167 saves it and #209 now returns it. Press Challenge on a claim, capture both states, add them to
   `docs/screenshots/CHECKLIST.md` and the report.
3. **The real tuning run, only if you want the live thresholds to be able to change.** Steps in `docs/TUNING_RUNBOOK.md`
   (Option A with a paid key and `make eval`, `make eval-results`, `make tune`; Option B resumable batches on the free tier;
   or the local model route in `docs/GPU_LAPTOP_RUNBOOK.md`). If it still recommends a change, Bilal applies it
   (new `thresholds_version`/`weights_version`, regenerated golden vectors and UI fixtures, registry update, verdict-guardian).
   If you skip it, ADR-013 stands and the report keeps the proxy figures labelled PROXY. Both outcomes are honest.
4. **Fill the remaining report cells** in `docs/report/REPORT.md`: behaviour checks and budget stops (section 6, the
   two rows still marked `[MEASURE]`). They are covered by tests (`services/orchestrator/tests/behaviour/`, the
   three-round cap, budget stop, empty source), so cite the test names and a `pytest` run; the "agreement and false GO of
   the real system" cell stays proxy unless step 3 is done.
5. **Fresh-clone success on a second person's machine** (`docs/FRESH_CLONE_TEST.md`, `scripts/fresh_clone_check.sh`).
   One failed run is logged and no success yet.
6. **Hand-checked fine-tune examples:** at least 60, checked by a person with `python -m finetune.review` (issue #220 asks for the drafts file). The assignment asks for at least 60 examples checked by hand, not for both members. One person can do all 60 (about 1 to 1.5 hours); to split them, give each person a separate drafts file (`--drafts`), because the tool shows every example from the first one to each reviewer. Never simulate.
7. **Key hygiene:** rotate the Groq and Kaggle keys that were pasted in chat. Nothing secret is in git (gitleaks is green).
8. **Final package:** sign `docs/contribution.md` (both members; the numbers match `git shortlog`), export the report PDF
   (at most 10 pages; screenshots are extra) and submit to GCR.

## 3. What is on Bilal (not you)
- Decide **ADR-015** (security limits accepted on the dev cluster). It is still "proposed"; do not mark it accepted for him.
- Sign `docs/contribution.md` and take part in the 60 hand-checked examples.
- Review PRs you open to his services (he is fast; approvals are dismissed by any push, so re-approve after a sync).

## 4. Known limits to state honestly in the report (already in section 8, keep them)
- Search with rerank: p95 2.7 s on CPU (target 500 ms); hybrid alone is 138 ms. A GPU or smaller reranker is the fix.
- Discover ideas rest on one platform (ADR-014); the verdict evidence gate is unchanged.
- The second verdict labeller, the fine-tune teacher and the retrieval-label review are AI, and the report says so.
- The scorer prompt does not delimit the idea text (ADR-015 row L1). Fix it in the next fine-tune cycle, so the training
  data and the prompt change together; changing it alone would mismatch the fine-tuned model.
- A cached typed-idea verdict now includes whatever objections that run accepted; entries cached before #207 have none
  until their TTL expires. Same behaviour structured ideas already had.
- Two Compare tests in `services/ui/tests/history.test.tsx` fail on Bilal's laptop only (CI is green); do not "fix" CI for it.

## 5. Working agreements that cost us hours (do not repeat)
- Never `--admin`, never force-push, never push to main; commit subjects start lower-case and body lines stay at most 100 chars.
- Deleting a branch closes any PR stacked on it (this closed #147 and #199): retarget to main before merging the base.
- Merging one doc PR makes the others conflict on `docs/ai-usage-log.md`: merge `origin/main` into the branch (keep both
  sides), do not rebase.
- A new prompt version needs the consumer to load it and the Dockerfile to copy it: check the code reads
  `config/prompts.yaml`, not just that the file exists (#181 shipped files nothing loaded).
- Run the real system end to end after every integration change; fakes hid the M6 evidence shape and the 5 s critic timeout.

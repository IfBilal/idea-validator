> **Superseded** by `docs/handover/HANDOVER.md` (2026-12-05) and the 2026-12-06 section of `PROGRESS.md`.

# Final handover, 2026-11-30: what is left, who it is on, and the exact state

Read this together with `docs/HANDOFF_2026-11-29.md` (full context, access by name, lessons) and `docs/audits/2026-11-29/`.
Question this answers: "is everything that is left strictly on Bilal?" **No.** It splits four ways.

## A. Needs Bilal (his review, or a decision in his services)
1. **Review and merge the open PRs** (green unless stated; approvals are dismissed by any push, so re-approve after a sync):
- #204 (T361, APPROVED) fix(k8s): score and judge claims on hosted-default
- #203 (IfBilal, REVIEW_REQUIRED) feat(agentops): a dashboard of cost per verdict and per-agent latency
- #202 (T361, REVIEW_REQUIRED) docs: measure search latency, the claim was unmeasured
- #200 (T361, REVIEW_REQUIRED) docs: screenshots 19 and 20 and the report rows they fill
2. **Decide the scorer model.** The free `hosted-qwen` throttles under real use (provider 429, then the proxy's own wait limit):
   with it every dimension abstained. #204 moves the scorer to `hosted-default` and the critic judge to `hosted-cheap` (its own token bucket;
   on the scorer's alias the judge queued behind it and `/check` timed out the whole run). Revert is two env values in `scripts/gen_k8s.py`.
3. **Validate-time Skeptic** (spec: Project.pdf Fig 3.2 step 6, M8-05, M12-05): it never runs for a typed idea because
   `structured_idea` is never set (`services/orchestrator/.../validate_nodes.py:714`). Needs the orchestrator to ask M8 to structure the
   idea first. His services, so I did not change it.
4. **ADR-015** (security limits accepted on the dev cluster: TLS, shared token, lockout trade-off, no per-user quota): accept or turn items into work.
5. A **full-system tuning run** only if he wants the proxy proposal (ADR-013: T_go 80, T_no 55) to change the live thresholds.

## B. Needs a human who is not Bilal
- **Taimoor**: rotate the Groq and Kaggle keys that were pasted in chat; sign `docs/contribution.md`; export the report PDF (at most 10 pages)
  from `docs/report/REPORT.md` (18 lines still carry a `[MEASURE]` marker: see below); decide whether the Reddit/Product Hunt sources stay off.
- **The other team member**: a successful fresh-clone run (`docs/FRESH_CLONE_TEST.md`, `scripts/fresh_clone_check.sh`; one failed run is logged, no success).
- Nobody else can do these: they are signatures, credentials and a second person's machine.

## C. I could still do myself and have not (not blocked by anyone)
1. **My ideas page** in the UI is a placeholder ("This screen arrives in a later slice"); History works and has the data.
2. **Discover "Open card"** goes to `/ideas/idea_xxx` and the gateway answers "request failed validation": Discover ideas are never saved as ideas.
   Needs a choice (save them, or link to a read-only card).
3. **Dev overlay replicas** (NFR-04): `k8s/overlays/dev` forces 1 replica of everything; gateway and verdict could run 2. Memory/disk permitting.
4. **Challenge live proof and screenshots 15 and 16**: unblocked by #204 once it deploys; the last flow needed it. See section E.
5. Remaining `[MEASURE]` cells in `docs/report/REPORT.md` that need a real measurement: agreement/false-GO of the real system (needs the tuning run),
   the "MAE vs human" and hosted columns of the fine-tune table, behaviour checks, replay (`python -m agentops.replay` was never run on a real run).

## D. Blocked by the environment, not by a person
- **Free LLM tiers**: about 10k tokens per Validate, per-model daily caps and a 1,000 output-tokens-per-minute cap on qwen. Run one flow at a time.
- **Disk** at 92 to 97 percent breaks Jenkins builds (it caused runs 24, 26, 29). Free your own caches first; builds now use `--network host` (#182).
- **Kaggle** GPU queue (hours) and no phone verification; the fine-tune ran once (provisional, AI teacher).
- The **GPU laptop** plan (`docs/GPU_LAPTOP_RUNBOOK.md`) is untested.

## E. State of the system when this was written
- Deploy branch `tmp/cluster2` (local, not pushed) = `origin/main` plus the unmerged PRs above; Jenkins polls it every 2 minutes and a push
  of any commit to it redeploys (it restarted my own test once). Runs 34 to 49 green; 24, 26, 29 to 33, 36 failed for disk, DNS and one real critic-image bug.
- Live and verified: Validate saved to History; What-if creates a version 2 (when scoring works); Discover returns ideas on 2,836 cards with
  `GAP_MIN_PLATFORMS=1` (ADR-014); drift report (screenshot 20); dashboard (screenshot 19); search latency measured (hybrid p50 96 ms; with rerank 2.4 s: misses NFR-05).
- Not verified live: **Challenge** (never had a card with claims), a scored Discover idea (they abstained under throttling).
- Screenshots: 20 of 22 numbered exist on main or in open PRs; **15 and 16 are missing**.
- Issues: #89 and #92 closed with honest comments; #88 and #49 open until the PRs above merge and 15/16 exist.

## F. Honest completion
Two independent scorers on 209 rows gave 84.8 percent weighted and 76.6 percent strict (before most of the fixes of 2026-11-29/30). My own estimate now:
about 88 weighted, 81 strict. It is an estimate: re-run the same scoring method (see `docs/audits/2026-11-29/`) for a number you can defend.

## G. Things that cost hours; do not repeat
Contract drift between services hides behind fakes (the M6 evidence shape, the 204 reply, prompt versions the code ignored, a Dockerfile that copied
the wrong prompt): run the real system end to end after every integration change. Prompt front-matter `output_schema` was never sent to the model until #195.
A subagent finding must be reproduced before acting (3 of 14 were overstated, 1 refuted). Never use `--admin` to merge; never print the token; commit
messages must pass commitlint (a subject that starts with an upper-case setting name failed once and the PR had to be rebuilt).

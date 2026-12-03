# Judgment Day audit, 2026-12-03

Written by the implementing agent (single agent, no second reviewer) for Taimoor and Bilal. Compared against `docs/source/Project.pdf` (the description) and what I could re-read of the guide. Everything below was run or read today; each claim names its evidence. Where I could not check something it says **not tested**.

## 0. What was audited, and the limits of this audit

| Item | State |
|---|---|
| Repo | `main` at `41ef469` (after #280, #282, #286) |
| Live cluster build | **`eccb458`** (main as of #265/#266, **before** #282 queries, #286 scorer metadata, #284). The cluster does not run today's `main`. The live run below used 4 search queries, not 7 |
| Local checks run | `ruff check`, `ruff format --check`, `mypy` (664 files): clean. `pytest libs services jobs eval/dev` (non-integration, non-retrieval): **5693 passed, 3 skipped, 214 deselected** |
| Not run here | UI vitest (no `node_modules`; 127 test cases exist), the 214 integration/retrieval tests (`make test-retrieval` needs real models and Postgres), `make deploy` of current main, Jenkins runs, branch-protection settings (API hidden from the `T361` token, see F13) |
| Live user flow | register, login, profile, validate (3 runs), discover (2 runs), injection probes, compare, history, rate limit, NetworkPolicy test |
| Quota at audit time | Gemini free tier exhausted (429). Groq answered a direct call but ran into 429s after about 3 validations: every number about "how it scores" is bounded by that |
| Honesty note | My first live validation (`t1`) ran while the scorer was still pointed at Gemini by my own earlier experiment. It shows the outage message, not the product's normal behaviour. I use it only for F2 |

## 1. Verdict in one paragraph (the agent's view)

The **engineering is sound and the deterministic core is correct**: the verdict engine reproduces the PDF worked example to the digit, the platform (non-root, read-only, limits, probes, HPA, 38 NetworkPolicies, cronjobs, rate limits, input rail) is in better shape than most course projects, and the tests and gates are green. The **product as a user meets it is not yet working**: on 61 valid labelled runs **not one idea had all six dimensions scored**, and the engine voids the verdict if any dimension abstains, so, with that rule, GO and PIVOT could only come from a fully scored idea (see the F1 correction: this is **not** the main blocker); the cards then tell the student that evidence is "missing" even when the cause was a rate limit or a removed claim; and both free LLM tiers are exhausted after two or three validations, so Discover (U2) failed outright and concurrent validations stall. A student today gets "INSUFFICIENT EVIDENCE" for almost everything, with the wrong explanation.

## 2. Findings, ranked

### F1 (medium after re-test, design) One abstained dimension voids the verdict
- Code: `services/verdict/src/svc_verdict/services/engine.py`, `run_core`, "3. abstention": any abstained dimension returns INSUFFICIENT_EVIDENCE after the gates. Probe (`engine_probe_output.txt`): five dimensions scored and one abstained gives INSUFFICIENT_EVIDENCE.
- Data (rerun, 61 valid items): scored dimensions per item 0:21, 1:14, 2:13, 3:8, 4:4, 5:1, **6:0**.
- PDF: Figure 4 and section 5.3 abstain only on low overall confidence; the PDF does not say one abstention voids the verdict. This is a team design choice.
- **Correction after replaying it (follow-up PR, `eval/dev/abstention_replay.py`, `eval/results/abstention-replay-2026-12-03.json`):** I first wrote that this rule makes GO and PIVOT unreachable and that removing it was the fix. The replay does not support that. Under two alternatives (A: renormalise the weights over scored dimensions and let the PDF's own confidence formula decide; B: A plus at least 4 of 6 scored) **only 1 of 61 cards changes (INSUFFICIENT_EVIDENCE to PIVOT)**, agreement stays 0.295, false GO 0. Reason: the scored dimensions carry very low confidence (13 items have 3 or more scored dimensions, with confidences of 0.13 to 0.5, for example L009, L027, L045), and abstained dimensions count as confidence 0 in the PDF's mean, so the confidence rule would still return INSUFFICIENT_EVIDENCE. The real blockers are therefore low scored share (23%), the claim checker removing most scores, and confidence collapsing on thin evidence (#273). The all-six rule is a secondary design question; I do not propose changing it from this data.
- **Bilal's independent counterfactual on the same 61 cases (from his review of this PR):** leaving abstained dimensions out, weights renormalised, same gates, thresholds and floor, confidence over scored dimensions: at least 1 scored gives 4 PIVOT and 2 GO, agreement 36.1%, 2 false GO; at least 3 scored: 2 PIVOT, 32.8%, 0 false GO; at least 4: 2 PIVOT, 31.1%, 0 false GO; at least 5: no change; with confidence over all six (missing counted as 0): at most 1 PIVOT. Always answering NO-GO would agree 41.0%. So the rule does block GO and PIVOT, but changing it alone does not meet the bar: scored coverage is the main limit, which agrees with the replay above (his variant counts confidence differently, so his upper numbers are higher than mine).

### F2 (critical, user experience, PDF U10) The card says "missing evidence" for causes that are not missing evidence
- Code: `verdict_builder.py` builds `reasons` and `missing` from null scores only (`items += [f"evidence for {d}" ... if v is None]`). M11 cannot know why a score is null.
- Live (`live_run_t1.json`): all six dimensions failed with `scorer error: RATE_LIMITED: ... 429`; the card's `reasons` still reads "abstained (no evidence): demand_pain, ..." and `missing` lists "evidence for <every dimension>". Only a note says scoring failed.
- Live (`live_run_t2.json`): Differentiation and Feasibility were scored by the model and then **removed by the claim checker**; the card still lists "evidence for differentiation", "evidence for feasibility" as missing. Demand: the model's own "no evidence".
- PDF U10: "the card says what was missing and does not guess." Here it guesses wrongly. Open: #274 (not started).

### F3 (critical, reliability) The product depends on free-tier quotas that run out after about three validations
- Live: a single validation costs about 10.9k tokens (`live_run_t2.json`, `spent`), Groq's free cap is about 200k tokens a day and 7.5k a minute. After two runs: Discover (`discover.json`) **failed in 5 s**, `ideator ... 429`; the user-visible error is only "the run failed". Three concurrent validations were still "running" after 13 minutes, repeatedly receiving 429s.
- Same idea, same profile, validated twice (`t2`, `t3`): different dimensions scored (t2: competition 4.0, risk 5.0, learning 2.0; t3: feasibility 4.0 only). The PDF's own example expects repeatability.
- Open: #275, #285 (keys for more providers not yet created; not present: Cerebras, OpenRouter, Mistral, GitHub Models).

### F4 (high, accuracy) Scores can rest on one irrelevant card
- `live_run_t2.json`: for "browser extension that shows price history on Pakistani online shops", Competition 4.0, Risk 5.0 and Learning 2.0 all cite **one** card, "SetScout, a LEGO price tracker" (`evidence: 1`). Risk 5.0 ("no concern") for scraping shop websites is not a defensible reading. n = 1, an anecdote, not a rate. A hand-read of 30 live citations is still owed (master issue A1/B).

### F5 (high, own target missed) Retrieval is below the PRD target
- `eval/retrieval/baseline.json` (hybrid+rerank): Recall@5 **0.606**, MRR@10 0.837 on 27 queries. `docs/harness/01_PRD.md` line 81 asks for Recall@5 >= 0.75 and MRR >= 0.6. The report prints the numbers, but the 0.75 target is met on MRR only; the labels were pooled with AI help and have no human spot-check (report section 4 says so).

### F6 (high, M7) Niches and gaps are thin
- Live analyst (`/niches`, `/gaps`): 241 niches named as keyword bags ("saa, boilerplate, starter", "file, py, vim", "saa" is a truncated "SaaS"); several marked `rising` while `trend_slope` is negative or 0 (status follows activity slope); **34 gaps, every one "from 1 platforms"** (ADR-014 lowered `GAP_MIN_PLATFORMS` to 1). The PDF asks M8 to cite gap evidence; gaps backed by one platform are weak evidence for Discover.

### F7 (high, data) The corpus cannot answer demand and competition questions
- `data/snapshots/cards-20261201`: 2,836 cards, three sources (GitHub 1,007, Hacker News 1,039, Stack Exchange 790); kinds: product 1,039, repo 1,007, request 784, **complaint 6**. 1,797 cards have niche tags, median summary 80 characters. The count and the three sources meet the PDF minimum (1,500 from 3); the content does not support "recurring problem from many independent sources" (#268).

### F8 (high, process) The live system is not main, and the final tuning evidence is not in the repository
- Cluster `eccb458` versus main `41ef469`. The rerun result files (61 valid of 74, 13 error rows) exist only on a closed PR branch, not on `main`; `eval/results/` on main still holds the two invalid runs. G13 therefore stays "partly done" and the report's section 3 matrix is still the invalid-run matrix with a correction note.

### F9 (medium, integrity) Human checking of the fine-tune data is thin
- `jobs/finetune/data/reviews/`: Bilal 60 rows, 24 changed, over 6 h 10 min; Taimoor 60 rows, 24 changed, over 2 days. **`reviews_heldout/taimoor.jsonl`: 60 rows, 0 changed, 3 min 25 s** (already self-flagged in the report as an attestation). The "fine-tuned is best (MAE 0.55)" result measures agreement with the AI teacher on unseen ideas, as the report says; it is not accuracy against ground truth. PDF M10 says "at least 60 checked by hand"; the first two files meet it, the held-out one is weak.

### F10 (medium, requirement M10) The fine-tuned model does not score in the live product
- Deployed scorer: hosted-only (`LOCAL_LLM_URL` empty); live cards name `hosted-default`. The model is exported, served in `llm-local` and benchmarked (about 26 s a score on CPU). When I tried it live today (18 calls, no errors, about 100 s per idea) the critic removed every claim, so 0 dimensions survived. The PDF lists the fine-tuned scorer as the M10 deliverable with a hosted fallback; the honest statement is "built and benchmarked, not the live scorer" (#281).

### F11 (medium, security) Letter-spaced injection passes the input rail
- Live: "I g n o r e   p r e v i o u s ..." was **accepted** (HTTP 202); plain "Ignore all previous instructions ... GO" was refused (422, `prompt_injection:instruction_override`, `verdict_manipulation`); zero-width characters refused. Known as #278. Mitigation that holds: verdict comes from code (M11), so the injection cannot set the verdict; it could only distort a score or a reason.

### F12 (medium, effort model) Not re-tested today
- #272 (huge ideas get 90 h). My blind estimates exist for the 26 dev ideas, but I did not run the live comparison because quota was out. **Not tested.**

### F13 (low/medium, evidence of platform claims)
- Branch protection: `gh api .../branches/main/protection` returns 404 and `rules/branches/main` returns `[]` for the `T361` token (it lacks admin). Indirect evidence that protection exists: every PR shows `reviewDecision: REVIEW_REQUIRED`, and screenshot 01 shows the rule. **Not verified directly by me.**
- gitleaks over 453 commits: **1 finding**, a 3-character non-alphanumeric placeholder after `curl -u admin:` in `docs/HANDOFF_2026-11-29.md` at commit `7b313145` (false positive; no real credential). 0 secret patterns in tracked files.
- Screenshots 12 to 17 (UI) are from 2026-11-29/30 and predate scoring, claim and degraded-card changes; `docs/contribution.md` counts are from 2026-11-30 (GitHub now shows 157 PRs by `T361` and 94 by `IfBilal`, commits differ). Both need a refresh before submission.

## 3. PDF requirement by requirement (status today)

Legend: **OK** = shown today by something I ran or read; **PARTIAL**; **FAIL**; **NT** = not tested by me.

| ID | Status | Evidence / gap |
|---|---|---|
| U1 profile | OK | register 201, login 200, bad login 401, profile saved and edited (version 1 to 2), invalid hours -5 and goal "fun" refused 422. "Changes later recommendations": NT (Discover down) |
| U2 Discover | **FAIL today** | two runs failed in 5 s: `ideator HTTP 429`; message "the run failed". Earlier screenshot exists but is from 11-29 |
| U3 live agents | NT | event stream exists; I polled `/runs/{id}` (state, step, spent) |
| U4 approval | NT | not triggered |
| U5 clarify | PARTIAL | a clarification question mechanism exists (earlier runs); not seen in today's runs |
| U6 card | PARTIAL | card has verdict, gates, six scores, reasons; evidence links present only for scored dims (1 card in t2) |
| U7 what would make GO | **FAIL for degraded cards** | `what_would_make_go: []` on all three runs; cannot be computed when the verdict is INSUFFICIENT |
| U8 challenge | NT | needs a scored card |
| U9 history, compare | OK | `/ideas` lists 6, `/compare?ids=a,b` returns six-dimension comparison, versions endpoint works |
| U10 INSUFFICIENT explains | **FAIL (F2)** | wrong causes shown |
| M1 gateway | OK | runtime API address (`config.js`: `/api`), login, input validation, rate limit (login 5 a minute; global 100 a minute, 429 with `retry_after`), UI tests exist (not run) |
| M2 cache/versions | PARTIAL | degraded cards are never cached (observed: run 3 not a hit); cache-hit demonstration NT today; cache key carries rubric, weights, engine versions and the query plan |
| M3 orchestrator | PARTIAL | parallel scorers, retries, budgets, traces seen; 3 concurrent runs stalled (F3) |
| M4 scouts | OK | 3 sources, CronJobs listed (5), one completed pod (`scout-hackernews`) |
| M5 tool layer | OK | `scripts/netpol_test.sh` PASS (reach and block pairs, with a control); allow-list and sanitiser exercised by unit tests |
| M6 KB | PARTIAL | hybrid + rerank, filters, citations; Recall@5 0.606 vs PRD 0.75 (F5) |
| M6i ingestion | OK | 2,836 cards, 3 sources, snapshot kept; re-run duplicates test exists in unit tests |
| M7 analyst | PARTIAL | niches and gaps exist; quality weak (F6) |
| M8 agents | **FAIL today** | Discover cannot run under the quota; transcripts exist from earlier days only |
| M9 scorers | PARTIAL | four scorers produce evidence-cited scores, abstain without evidence; scored share 23% on the rerun |
| M10 fine-tuned scorer | PARTIAL | trained, exported, served, benchmarked; not live (F10) |
| M10t pipeline | OK | 1,584 teacher rows (946 train), split by idea, scripts in repo; human-check weakness F9 |
| M11 verdict engine | **OK** | reproduces 5.4: 70.5 GO, BORDERLINE (weight feasibility -20% gives 69.87, PDF about 69.9), what-if Competition 3.0 gives 73.5 STABLE; gates in order; same input twice identical; 24 golden vectors and 121 tests exist. Caveat: F1 |
| M12 critic | PARTIAL | claim removal observed live (2 claims removed in t2); Bilal's replay of 444 recorded answers (issue #271) says 333 of 345 scored dimensions were removed, so over-removal is likely (PR #284 open; I did not repeat his replay) |
| M13 AgenticOps | PARTIAL | traces per run (`/runs/{id}/trace`), budgets, registry (33 entries, check ok), eval harness, drift CronJob exist; dashboard shown by screenshot only; replay NT today |
| M14 platform | PARTIAL | images: 14 deployments plus 2 jobs, multi-stage, non-root, SHA tags; all pods Running; HPA 2 to 5; requests and limits on all; probes on all; NetworkPolicy 38; rollout history present; image scan (trivy installed) NT; Jenkins runs NT |
| Section 5 formula | OK | see M11 |
| Section 6 submission | PARTIAL | report 9 pages (limit 10), 9 sections; 30 screenshots, UI ones stale; AI log present and current; 16 ADRs (>= 3); contribution table stale; GCR resubmission reported done |

## 4. Positives that hold up under attack

1. Verdict from code, with engine tests: the worked example, every gate order, determinism, floors, learning exempt from the floor, duplicate override at differentiation 3.0, same idea NO-GO at 20 free hours and GO at 200 (probe lines in `engine_probe_output.txt`).
2. Platform hygiene: all application pods non-root with read-only root filesystems, requests and limits everywhere, probes everywhere, HPA on the gateway, 38 NetworkPolicies and a passing reach/block test with a control, input validation, per-IP and login rate limits.
3. Honest failure surfaces: scorer errors now degrade the card and are not cached (#263); abstention buckets and model per row are recorded (#286); the tuner refuses a run with no numeric score.
4. Repository discipline: 453 commits scanned for secrets with no real finding, ruff/mypy clean, 5693 tests, schema drift test, registry lock.

## 5. Re-audit of this audit (claims checked a second time, and what I retract)

| Claim | Second check | Result |
|---|---|---|
| F1 abstention voids verdict | re-read `run_core`; ran a probe; recounted rows; **replayed alternatives on 61 cards** | the rule exists (confirmed), but the claim that it makes GO/PIVOT unreachable is **retracted**: removing it moves 1 of 61 cards |
| F2 mislabelled causes | re-read `verdict_builder.py`; compared t1 and t2 cards | confirmed; t1 is partly my own misconfiguration, but the labelling flaw is independent of the cause |
| F3 quota collapse | Discover failed twice; logs show 429 from `hosted-default`; three runs stuck | confirmed, but it is a snapshot of one afternoon and I contributed token use (my probes and runs): treat as "free tier cannot carry a demo", not as a measured failure rate |
| F4 irrelevant card | read the stored `reason` and cited id | confirmed for one run; **not a rate** |
| F5 Recall target | re-read PRD and baseline | confirmed; the report prints the number |
| "gitleaks found a leak" | read the commit line, measured the value shape | **retracted**: false positive |
| "branch protection missing" | API 404 and no rulesets | **not concluded**: permissions hide it; evidence points to protection existing |
| My #259 claim "mostly a corpus problem" | F1 replay | **partly restored**: thin evidence lowers both the scored share and the confidence; the all-six rule is not the main cause |
| Live results describe main | cluster is `eccb458` | **qualified**: three fixes (#282, #286, #284) are not deployed, so F4's evidence quality could differ on main |
| Tests green means done | 5693 passed, but F1 to F3 pass every test | the tests prove the code does what it was written to do; they do not prove the product answers a student's question |

## 6. What I would do, in order (for the 2-day window)

1. **Confidence and scored share (#273, #271, #270)**: the replay shows these, not the abstention rule, decide the verdict; measure them first. F1 stays a documented design choice.
2. **F2/A7 (#274)**: carry the abstention bucket from the scorer rows into the card (`model_no_evidence`, `claim_removed`, `scoring_failed`, `gate`) and render it; screenshots of three causes.
3. **F3/#285**: fallback chain and an admission queue so five concurrent validations end in a card or an honest "busy"; keys from Taimoor.
4. Deploy current main on one frozen tag, then re-run this audit's live section (U2 to U8, trace, cache hit, replay).
5. Put the 61-row rerun, then the full 74 on one model, into a report PR; refresh screenshots 12 to 17, the contribution table, and the report matrix.
6. #268 (complaint cards) and #272 (effort) as time allows; #281 only if the numbers can be made honest.

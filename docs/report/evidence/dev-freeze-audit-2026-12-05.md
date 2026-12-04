# Dev set, three measured builds and an audit of why there is no GO (2026-12-04/05)

One reader (Taimoor's agent). Set: `eval/dev/ideas.jsonl` (26 ideas), Qwen2.5-14B on the free Kaggle GPU through M5. Never the 74 labelled ideas. **Every count below is on ok rows only** (status ok: every score came from the pinned model). A row where a fallback model answered (`other_model`) or the run failed is an error row and is excluded from counts and verdicts; the number of such rows is given.

| | run 1, 82f79f6 | run 2, 6663d85 | run 3, 6663d85 + 160 law/security cards |
|---|---|---|---|
| code | m11@v2, scorer@v5, name rule with the descriptor exemption | exemption removed (#323), stack names not competitors (#325), all 13 services on one tag | same as run 2 |
| corpus | 2,836 cards | 2,836 cards | 2,996 cards (160 Stack Exchange law, security, webmasters; removed again afterwards) |
| ok / other_model / failed rows | 18 / 4 / 4 | 23 / 3 / 0 | 26 / 0 / 0 (the first pass had 6 failed rows: the sign-in token expires after 3,600 s; the harness now signs in per idea) |
| dimensions scored (ok rows) | 13 of 108 (12%) | 19 of 138 (14%) | 27 of 156 (17%) |
| per dimension: demand, comp, diff, feas, risk, learn | 2, 4, 2, 4, 0, 1 | 6, 3, 2, 5, 0, 3 | 3, 5, 3, 11, 1, 4 |
| verdicts (ok rows) | INSUFFICIENT 12, NO-GO 6 | INSUFFICIENT 13, NO-GO 10 | INSUFFICIENT 14, NO-GO 12 |
| most scored dimensions on one ok idea | 3 | 3 | 5 |

**No valid run produced a GO or a PIVOT.** In the first pass of run 2, D021 and D022 showed PIVOT, but both rows are status error / `other_model` (their competition score came from hosted-gemini-flash, a fallback): they are mixed-model rows, excluded, and not a result. On the re-run both fell back to INSUFFICIENT_EVIDENCE with three scored dimensions. I do not claim the cause of the change; the files do not show it.

Run-to-run differences (run 3 against run 2: 27 against 19) mix several changes (new cards, the fallback chain, run order) and are not attributed to any one of them. Two or three runs are not a rate.

Why there is no GO (from the cards): (1) risk is scored on 0 of 41 ok idea-rows in runs 1 and 2 and on 1 of 26 in run 3, and m11@v2 needs risk for a GO; the rubric's 5 means "no concern found" and there is nothing to quote; evidence-or-abstain (hard rule 2) stays, so **GO was not reached because risk had no citable evidence**. The single risk score of run 3 (D019, 5.0) is an absence claim ("no legal, privacy, safety or platform concern is mentioned") resting on two to-do app blurbs: not real risk evidence (a known limit, see below). Adding 160 Stack Exchange law, security and webmasters cards did not make risk scorable; they were removed and the corpus is the committed `cards-20261201` (2,836); (2) eight dev profiles have 40 h against 60 to 100 h: the feasibility NO-GO is correct; (3) in run 1 the relevance check rejected 69 quotes; I read all 69: about 59 correct, about 10 wrong (similar products judged not relevant); (4) bug fixed in #325: the student's own stack (React, Python) was removed as a competitor on learning claims (17 of 22 learning dimensions removed in run 1); (5) deployment drift: the profile image did not know the scorer@v4 score fields, so every card of run 1 said "verdict not saved to your history (HTTP 422)"; gone after all services were rebuilt at one tag.

Survivor hand read, run 2, 28 scored dimensions (all rows then; 19 of them on ok rows): 20 supported, 8 not. Not supported: D002 and D024 competition 4.5 ("no direct competitor" scored high while the cited quote is a similar tool or unrelated), D019 demand 3.0 (quote "Hey gang, Moe here."), D018 demand 3.0 (quotes "Finds posts by people with the problems your product solves" and "Cross-platform, extensible, privacy-focused."), D012 feasibility 3.0 ("feasible with some overtime" at 75 h against 40 h), D011 demand 3.0 (weak), D023 learning 2.0 and D007 learning 1.5 (generic). No invented competitor name was found among the survivors.

**Known limit (decided with Bilal, no new rule before submission):** absence claims ("no competitor", "no concern") are accepted with any quote; examples D002 competition and D024 competition (run 2), D019 risk (run 3).

Not measured: the retrieval baseline after the 160 cards (it indexes a committed snapshot, not the live corpus), so Phase 3 is not green and the corpus stays `cards-20261201`. An earlier first attempt that added 1,009 cards (GitHub repository cards with spam among them, no issue cards; the cluster has no GitHub token) and a second that added 601 noisy Stack Exchange cards were removed.

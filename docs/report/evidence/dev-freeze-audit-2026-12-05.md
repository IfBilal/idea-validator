# Dev set, two measured builds and an audit of why there is no GO (2026-12-04/05)

One reader (Taimoor's agent). Set: `eval/dev/ideas.jsonl` (26 ideas), Qwen2.5-14B on the free Kaggle GPU through M5, fallback chain Groq, Gemini, GLM. Never the 74 labelled ideas.

| | run 1, build 82f79f6 | run 2, build 6663d85 |
|---|---|---|
| code | main + m11@v2 + scorer@v5 + name rule WITH the descriptor exemption | same, descriptor exemption removed (#323), stack names not competitors (#325), all 13 services on one tag |
| rows ok / other_model / error | 18 / 4 / 4 | 23 / 3 / 0 |
| dimensions scored, ok rows only | 13 of 108 (12%) | 19 of 138 (14%) |
| dimensions scored, all rows | 22 of 156 (14%) | 28 of 156 (18%) |
| by dimension (demand, comp, diff, feas, risk, learn) | 3, 6, 3, 7, 0, 3 | 7, 6, 2, 8, 0, 5 |
| verdicts | INSUFFICIENT 14, NO-GO 8, 4 not run | INSUFFICIENT 14, NO-GO 12 |
| most scored dimensions on one idea | 4 | 3 |

Run 2 first pass (before the 7 non-ok rows were re-run, file `...pass1.rows.jsonl`): **2 PIVOT** (D021, D022: four scored dimensions, risk missing), 12 INSUFFICIENT, 8 NO-GO. On the re-run both fell to three scored dimensions (INSUFFICIENT). The model is not deterministic between runs, so a PIVOT on four ideas of this kind is possible but not reproducible; two runs are not a rate. No GO in any run.

Why there is no GO (from the cards): (1) risk scored in 0 of 52 idea-runs, and m11@v2 needs risk for a GO; the rubric's 5 means "no concern found" and there is nothing to quote; hard rule 2 forbids a score without evidence, so the fix is evidence (#326), not a rule change; (2) eight dev profiles have 40 h against 60 to 100 h: the feasibility NO-GO is correct; (3) the relevance check rejected 69 quotes in run 1; I read all 69: about 59 correct, about 10 wrong (similar products judged not relevant); (4) bug: the student's own stack (React, Python) was removed as a competitor on learning claims (17 of 22 learning dimensions removed in run 1), fixed in #325; (5) deployment drift: the profile image did not know the scorer@v4 score fields, so every card said "verdict not saved to your history (HTTP 422)" in run 1; gone in run 2 after all services were rebuilt at one tag.

Survivor hand read, run 2, 28 scored dimensions: 20 supported on the idea, 8 not. Not supported: D002 competition 4.5 and D024 competition 4.5 ("no direct competitor" scored high while the cited quote is a similar tool or an unrelated learning card: an absence claim is accepted with any quote), D019 demand 3.0 (quote "Hey gang, Moe here."), D018 demand 3.0 (quotes "Finds posts by people with the problems your product solves" and "Cross-platform, extensible, privacy-focused."), D012 feasibility 3.0 ("feasible with some overtime" at 75 h against 40 h), D011 demand 3.0 (weak), D023 learning 2.0 and D007 learning 1.5 (generic). No invented competitor name was found among the survivors (Fattura, Olumino, DecksMD, Ashareeri are cards). Known limit for Bilal: absence claims ("no competitor in the evidence") need a rule of their own.

Not measured: the 20 hand-read cards of Phase 3, the retrieval baseline after any new ingestion (the 1,009 cards of a first attempt, all GitHub repo cards with spam among them and no issue cards, were removed; the corpus is back to 2,836 = cards-20261201; retrieval was not re-run after the removal).

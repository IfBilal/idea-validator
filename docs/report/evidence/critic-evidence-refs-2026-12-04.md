# Claim checker on the dev baseline: hand read, a false-positive rule fixed, what is left (#271, A1)

Source: the 20 ok cards of `eval/results/dev-baseline-kaggle-2026-12-04.json` (scorer Qwen2.5-14B on a
Kaggle GPU; 106 claims checked, 12 survived, 94 removed). Cards fetched from the gateway; evidence from M6.
The read below is mine alone (one reader, no second judge); the sample of removed claims is random
(seed 7) from the 94.

## 1. Hand read of all 12 surviving claims
Does the cited card say what the claim says, and does it bear on this idea?
- Clear support on the idea (5): D007 risk (a school fees system), D012 risk (PDF table extractor),
  D016 feasibility and risk (existing flashcard apps), D023 learning (LLM-from-scratch cards).
- Weak or partial (3): D002 risk (SetScout is a price tracker, but the second cited card, a
  click-to-guide extension, is unrelated), D008 learning (analysis, the card only shares words),
  D012 demand (says 'no specific mention', the two cards are unrelated).
- **Card unrelated to the idea (4):** D004 demand (a gift-exchange site for a flatmates' grocery
  list), D017 learning (a job-search tool and a dedup request for comparing job offers), D020 demand
  and learning (an open-webui web-search bug for a weather app).
So **5 of 12 survivors are clearly supported on the idea; the team target is 27 of 30**. The checker
keeps claims that are true of an irrelevant card, as #270 found.

## 2. Hand read of 18 removed claims
- Rightly removed (3): D022 risk ('no concerns', no card says so), D002 learning (the cards do not say
  it), D021 competition (no card named).
- **Wrongly removed (15):** 10 because the competitor or name rule fired on an evidence label (`E1`,
  `E2`, `E3`, `E10`), an evidence id with its `#` dropped (`E8f3e1b92c0`), the heading word `EVIDENCE`, or
  an ordinary word (Urdu, English, Pakistani, Lego, Christmas, Markdown); 5 because the reason rests on
  the profile or computed features (effort within the hours, skills) and no card can say it, although
  #279 A1(c) decided those may support feasibility and learning reasons.

## 3. What this PR changes, and what it measured
Evidence labels, ids without `#` and `EVIDENCE` are no longer read as product names (M12
`competitors.py`, `entities.py`; planted unsupported names such as Asana still removed, tests added).
Replay of the 106 claims through the checker with the deterministic lexical judge
(`replay_critic_dev.py`; the live support judge is an LLM, so absolute counts differ):

| | before (main) | after |
|---|---|---|
| supported | 4 | 5 |
| competitor not in KB | 34 | 20 |
| name not in cited evidence | 10 | 8 |
| quote does not support | 58 | 73 |

**The fix removes 16 wrong rule firings but only one more claim survives**, because the others then fail
the support check. The fix is correct and safe; it is not what limits the product.

## 4. What does limit it (decisions for Bilal, nothing applied here)
1. The 5 profile-based claims need the features and profile to reach M12 (schema change) to be
   judged as #279 A1(c) decided.
2. The words that are not products (Urdu, Lego, Christmas, Markdown, Pakistani) need the idea text in
   the request, as #271 asked in its first point and #284 only partly did.
3. The 4 survivors on unrelated cards need a relevance rule on the cited card; the reranker score
   separates relevant cards with AUC 0.78 (`relevance-signals-2026-12-04.md`).
Not verified: a live run with this change (the cluster still runs main's critic).

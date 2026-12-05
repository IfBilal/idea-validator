# #273: does the citation scale decide most verdicts? (analysis only, 2026-12-05)

Question (issue #273): `scaled_confidence = model_confidence x min(1, cited_ids / 3)` (`services/validators/.../blend.py`, ADR-006) makes one citation worth a third. Does that decide most verdicts, and what would a gentler scale change?

## Method
58 saved development-set cards (the 26 development ideas, several runs on 2026-12-04 and 2026-12-05, every card that has its `verdict_input`; not the 74 labelled ideas). For each card the exact `verdict_input` was POSTed to the live M11 (`verdict` service, tag 054f06c, config m11@v2, T_go 70, T_no 50, confidence floor 0.5) to replay the saved verdict, then again with each scored dimension's confidence recomputed: raw model confidence = saved confidence divided by `min(1, n/3)`, then rescaled by the alternative. Scores, gates and weights are untouched. M11 is pure Python, so no model was called.

## Result (verdicts of the 58 cards)
| scale | INSUFFICIENT_EVIDENCE | NO-GO | PIVOT | GO |
|---|---|---|---|---|
| saved verdicts | 28 | 26 | 3 | 1 |
| replay, same input | 28 | 26 | 3 | 1 |
| current: n/3 | 28 | 26 | 3 | 1 |
| gentler: n/2 | 27 | 26 | 4 | 1 |
| any citation counts in full (n >= 1) | 27 | 26 | 4 | 1 |
| 0.5 + 0.5 x n/3 | 27 | 26 | 4 | 1 |

The replay reproduces every saved verdict (M11 is deterministic). **Each alternative changes exactly 1 card of 58 (INSUFFICIENT_EVIDENCE to PIVOT), and no card becomes a GO or leaves GO.** So no false GO is created on this set (n = 58 cards, mostly from the same 26 ideas: small).

## Reading
The scale is not what stops most verdicts. 28 of 58 are INSUFFICIENT_EVIDENCE because fewer than 4 of 6 dimensions are scored (m11@v2, ADR-016) and 26 are NO-GO from the hours gate; confidence decides one card. The issue's premise (thin citation plus a few abstentions decides the verdict) holds for the overall-confidence floor in a few cases (D016: 4 dimensions scored, confidence 0.475 below 0.5), but changing the scale would not change the picture.

## Recommendation
**Keep the scale as it is** (ADR-006 and the harness define it; changing it needs Bilal's yes, an ADR and a rerun, and it buys one PIVOT in 58). Nothing is merged for this issue. The real limit stays the share of scored dimensions (corpus evidence and model capacity), not confidence.

## Not shown
Run-level traces and the labelled 74 (not used on purpose); cards from runs of different corpus states (some used the removed softwarerecs cards, see PR #343); alternatives that change the 0.5 floor (a threshold, not allowed here).

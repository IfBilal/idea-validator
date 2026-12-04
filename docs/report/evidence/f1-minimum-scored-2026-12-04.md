# F1: a verdict needs 4 of 6 scored dimensions (engine m11@v2), replay on the 61 valid rerun cases

Rule, tests and ADR: `docs/decisions/ADR-016-minimum-scored-dimensions.md`, `docs/harness/08` steps 3 to 7,
`config/verdict.yaml` `coverage`, `services/verdict/tests/unit/test_coverage_f1.py` (and 3 new golden vectors; the
one golden vector that changed is the 'risk scorer abstained' case: INSUFFICIENT_EVIDENCE before, PIVOT now, because
five of six are scored and GO needs risk). The PDF worked example is unchanged (70.5 GO, BORDERLINE, 73.5 STABLE).

Replay (`replay_f1_rerun.py`, result `replay-f1-rerun-2026-12-04.json`; no model call; scores as the live system
produced them on the labelled set before the fixes, labels are Bilal's human verdicts; 'before' is the same code
with `min_scored` 6, which reproduces the committed live run: 44 INSUFFICIENT_EVIDENCE, 17 NO-GO, agreement 18 of 61):

| | INSUFFICIENT_EVIDENCE | NO-GO | PIVOT | GO | agreement with human | false GO |
|---|---|---|---|---|---|---|
| before (v1 rule) | 44 | 17 | 0 | 0 | 18 of 61 | 0 |
| after (m11@v2) | 42 | 17 | 2 | 0 | 19 of 61 | 0 |

So on these 61 cases the rule changes two verdicts (to PIVOT), adds one agreement, and no false GO. The gain is small because
only 5 of 61 items had four or more scored dimensions; the rule matters once the claim check lets more scores through (plan v3
Phase 1). Not verified here: the verdict-guardian review was not run; a live run on the cluster with m11@v2 (M11 is not rebuilt in the
cluster yet); the card and UI text for 'covers n of 6' (the reasons carry it, the UI has not been changed).

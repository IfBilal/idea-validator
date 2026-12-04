# ADR-016: a verdict needs 4 of 6 scored dimensions (engine m11@v2)

Status: accepted by Bilal ("yeah whatever u find best", issue #279, 2026-12-03). Built by Dev A on 2026-12-04. Owner: Dev B (M11).

## Context
`m11@v1` returned INSUFFICIENT_EVIDENCE as soon as any one of the six dimensions was unscored. The PDF (Figure 4, 5.3)
abstains on low confidence, not on any single gap. On the live dev set (26 ideas, 2026-12-04) the scorers return a score for
most dimensions but one missing dimension decided the verdict, so every idea that passed the gates ended INSUFFICIENT_EVIDENCE.

## Decision (config/verdict.yaml `coverage`, engine `m11@v2`)
1. Gates are unchanged and first. 2. Fewer than `min_scored` (4) scored dimensions: INSUFFICIENT_EVIDENCE naming the unscored ones.
3. Score over the scored dimensions with their profile weights renormalised to 100 (all six scored: identical to v1, PDF example 70.5).
4. Confidence is the mean over the scored dimensions plus the sources term; below 0.5 stays INSUFFICIENT_EVIDENCE.
5. Thresholds, floor and weight presets are unchanged. 6. **No GO** unless demand_pain, competition, differentiation, feasibility and risk
are all scored (only learning may be missing): the score would be GO but a required one is unscored gives PIVOT, the reason names the missing dimension
first. 7. The card always lists unscored dimensions (`missing`, reasons) and says the score covers n of 6.

## Consequences
- More ideas get a PIVOT or NO-GO with 4 or 5 scored dimensions; GO is only possible with five required dimensions scored. No threshold is lowered.
- The cache key contains the engine version, so cached cards of m11@v1 miss.
- A model never sets or adjusts the verdict; an unscored dimension is never invented (what-if and sensitivity skip it).
- Replay on the 61 rerun cases and the dev set: see the evidence note of the PR.

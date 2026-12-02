# Labelling record: `labelled_set.ai.jsonl` (74 ideas, AI labels)

> This file documents the **AI-labelled** set, kept as `labelled_set.ai.jsonl`. The set the evaluation and the
> tuning use is `labelled_set.jsonl`, built from Bilal's human labels (`make_labelled_set.py --single bilal`, then
> the two-labeller run once Taimoor's column is in). The AI set remains useful as a comparison, never as ground truth.

**Who labelled:** Claude (AI), on 2026-11-28, at Taimoor's explicit instruction to label all 74 candidates end to
end and document it. **These are AI labels, not human labels** (`labelled_by: "claude-ai"`, `human_reviewed: false`
on every row). Any agreement figure computed against this file is agreement with an AI-labelled set. Bilal and
Taimoor can still label independently with `REVIEW_WORKSHEET.md` and replace it via `make_labelled_set.py`.

## Method
1. Pass 1 was the AI first draft (`labelled_set.draft.jsonl`, same author family, so it is not an independent label).
2. Pass 2 (this file): every one of the 74 rows was re-read against its cited cards in
   `data/snapshots/cards-20261127.jsonl.gz` and judged with the gate order of
   `docs/harness/08_VERDICT_ENGINE_SPEC.md`: evidence (>= 3 sources on >= 2 platforms) then feasibility (hours), risk
   blocker, duplicate (differentiation >= 3), then score bands. The same idea with different profiles was checked for
   profile sensitivity (L001/L002, L005/L006, L014/L015, L020/L021, L044/L045, L052/L054, L057/L058).
3. Where pass 2 disagreed with the draft, the change and reason are in `OVERRIDES` in `label_by_claude.py` and in each
   row's `notes`. Four rows changed: L010 GO to PIVOT, L054 PIVOT to NO-GO, L061 PIVOT to NO-GO, L063 PIVOT to NO-GO.

## Result
74 rows: 28 INSUFFICIENT_EVIDENCE (thin_evidence), 26 NO-GO (clear_nogo), 10 PIVOT (borderline), 10 GO (clear_go).
Each category meets the >= 10 minimum (A-16).

## Convention decided (the open question in the worksheet)
A hard legal, safety or feasibility blocker with no KB cards (L012 to L019, L022, L023) is labelled **NO-GO**, what a
person would conclude. The engine's evidence gate runs first and would return INSUFFICIENT_EVIDENCE for those. That
mismatch is intended to show up as a disagreement in the evaluation, and is a finding about gate order (a blocker
named by the risk scorer is itself evidence), not a labelling error.

## Limits (be honest in the report)
- One labeller, no inter-annotator agreement, and the first draft had the same author family: anchoring is likely.
  Pass 2 changed 4 of 74 rows (5%), so most of this set is the draft confirmed, not independently re-derived.
- The snapshot is developer-centric: all 28 thin-evidence rows exist because the KB has no cards, not because the idea
  is bad. Verdicts judge the KB as it is on 2026-11-27.
- Labels use only evidence in the KB (hard rule 2), not outside knowledge, so for example a real-world competitor that
  the KB lacks does not turn a GO into a NO-GO.

## Agreement with Bilal's human labels (2026-11-29, `compare_labels.py`)
74 shared items, rows are Bilal (human), columns are the Claude AI labels (GO, PIVOT, NO-GO, INSUFFICIENT_EVIDENCE):

| Bilal \ Claude | GO | PIVOT | NO-GO | INSUFF. |
|---|---|---|---|---|
| GO | 4 | 3 | 0 | 3 |
| PIVOT | 3 | 3 | 3 | 7 |
| NO-GO | 2 | 4 | 23 | 7 |
| INSUFFICIENT_EVIDENCE | 1 | 0 | 0 | 11 |

Observed agreement 0.554 (41 of 74), Cohen's kappa 0.381 (fair). Against the unrevised AI draft it is also 0.554
(kappa 0.391), so the second AI pass did not move toward the human labels. The biggest gap (14 of 33 disagreements)
is Bilal answering PIVOT or NO-GO where the AI answered INSUFFICIENT_EVIDENCE: the AI followed the engine's gate
order (no evidence in the KB means no verdict), the human judged the idea on its merits. That is the convention
question of REVIEW_WORKSHEET.md, answered by Bilal as NO-GO when a blocker is real. A third label (Taimoor's) is
still needed before the disagreements can be resolved. These numbers are agreement with a person, not accuracy.

## Blind second AI labeller (2026-11-29, at Taimoor's instruction instead of a second human)
Taimoor asked that the second label column be done by the AI and documented as such. To make it independent, a fresh
Claude subagent (Sonnet 5.5, medium effort) labelled all 74 items seeing only the idea, the student profile, the
knowledge-base cards and the verdict rules (`eval/labelled/BLIND_LABELLER_RULES.md`, same gate order as spec 08 and Bilal's convention that
a real blocker is NO-GO). It never saw Bilal's column, the earlier AI labels or the worksheet, and the hints in
`candidates.jsonl` were stripped from its input. Its labels are in `labelled_set.ai_blind.jsonl`
(`labelled_by: claude-subagent-blind`, `human_reviewed: false`). **This is a second AI labeller, not a second human:**
the project must not call the set "double human labelled".

Result against Bilal (rows) with the blind labeller (columns GO, PIVOT, NO-GO, INSUFF.):

| Bilal \ blind AI | GO | PIVOT | NO-GO | INSUFF. |
|---|---|---|---|---|
| GO | 1 | 1 | 0 | 8 |
| PIVOT | 0 | 2 | 0 | 14 |
| NO-GO | 0 | 1 | 18 | 17 |
| INSUFFICIENT_EVIDENCE | 0 | 0 | 0 | 12 |

Agreement 0.446 (33 of 74), Cohen's kappa 0.268. The blind labeller against my earlier second pass: agreement 0.662,
kappa 0.476. The blind labeller gave INSUFFICIENT_EVIDENCE to 51 items (Bilal 12, my pass 28): it applied the
evidence gate strictly (fewer than 3 relevant cards on 2 sources) while Bilal judged ideas on their merits. Both AI
labellers disagree with the human in the same direction, which says the human-versus-AI gap is a convention gap (merit
versus gate), not noise. It also matters for the engine: a live run retrieves about 15 sources on 3 platforms even for
a loosely related idea, so the engine's evidence gate is looser than the blind labeller's reading, and neither AI set
predicts the engine's gate. The final set stays Bilal's human labels (`labelled_set.jsonl`); the AI sets are for
comparison only, and the evaluation job refuses to tune on them (#122).

## The final set: Bilal (human) + an AI second labeller, human label decides (2026-11-29)
The `taimoor` column of `REVIEW_WORKSHEET.md` is Taimoor's column, labelled for him by Claude Code (an AI, the blind
labeller) at his instruction, and marked as such in the worksheet header and in each row's notes. `labelled_set.jsonl` is built in the two-labeller mode
(`make_labelled_set.py --ai-second ...`): 33 rows where both agree, 41 rows where they differ and **Bilal's human label
decides** (`resolved_by: bilal: human label wins`). Every row records `labels` (both columns) and `second_labeller`. The
final verdicts are therefore all human decisions (10 clear GO, 36 clear NO-GO, 16 borderline, 12 thin evidence), so the
set is not provisional and the evaluation and tuning job accepts it. Sets that are AI-only (`labelled_set.ai.jsonl`,
`labelled_set.ai_blind.jsonl`) stay refused by the tuner (#122). This is a human-plus-AI set, not two humans: reports must
say so.

## Effort estimates added (2026-12-02)

The first real evaluation run (4 of the 74 items) failed on all four with `unanswered_question`: the system asks for an effort
estimate when the scorers cannot provide one ("No verdict can be given without an effort estimate"), and the labelled set had no
`estimated_effort_hours` for the harness to answer with. Every item now has one.

How they were made: a Claude Code session (an AI) estimated, for each idea, the hours a competent student team needs to build a working
version, **from the idea text alone**, before looking at any verdict, category or label. They are rough, one value per idea
(the same idea with a different profile gets the same estimate), capped at 10,000 (the engine's maximum) for ideas that are out of
reach for anyone (a new large model, worldwide maps, a self-driving stack). They are inputs, not labels, but they decide the
feasibility gate, so a different estimate can change a verdict: that is a limit of the tuning result, not a hidden knob. Bilal, as the
labeller, should review them.

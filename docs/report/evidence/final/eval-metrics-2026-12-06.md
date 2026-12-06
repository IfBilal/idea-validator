# Evaluation metrics, regenerated from `eval/results/run74-flashlite-2026-12-06/20261206T052154Z.json`

Items: 74 valid of 74 (0 errors). Scorer calls: {'hosted-gemini': 444}. Tag 7e0c101. Dimensions scored: 189. Labels: 74 human-reviewed.

## Confusion matrix (rows human, columns system)

| human \ system | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE | total |
|---|---|---|---|---|---|
| GO | 0 | 2 | 2 | 6 | 10 |
| PIVOT | 0 | 2 | 6 | 8 | 16 |
| NO-GO | 0 | 8 | 14 | 14 | 36 |
| INSUFFICIENT_EVIDENCE | 0 | 0 | 3 | 9 | 12 |

## Per class

| class | support | predicted | recall | precision | F1 |
|---|---|---|---|---|---|
| GO | 10 | 0 | 0/10 (0.0%) | no predictions | 0.00 |
| PIVOT | 16 | 12 | 2/16 (12.5%) | 2/12 (16.7%) | 0.14 |
| NO-GO | 36 | 25 | 14/36 (38.9%) | 14/25 (56.0%) | 0.46 |
| INSUFFICIENT_EVIDENCE | 12 | 37 | 9/12 (75.0%) | 9/37 (24.3%) | 0.37 |

Balanced accuracy (mean recall over classes with support): 31.6%. Macro-F1: 0.24.

**GO recall 0 of 10; GO precision 0 of 0 predictions (the system never said GO, so precision is undefined and "0 false GO" is vacuous).**

## Against the constant answer

- Agreement: 25/74 = 33.8% (95% 24.0% to 45.1%).
- Always NO-GO: 36/74 = 48.6% (95% 37.6% to 59.8%).
- McNemar exact, system versus always-NO-GO: system right and constant wrong 11, constant right and system wrong 22, two-sided p = 0.080.
- Kappa system versus human: 0.080.

## Coverage and selective accuracy

- Coverage (verdict other than INSUFFICIENT_EVIDENCE): 37/74 = 50.0% (95% 38.9% to 61.1%).
- Accuracy on the answered subset: 16/37 = 43.2% (95% 28.7% to 59.1%).
- Items by number of scored dimensions (0 to 6): [14, 9, 13, 16, 7, 12, 3]; mean 2.55.

## Risk-coverage curve (answered items ranked by confidence, most confident first)

| coverage of answered items | items | accuracy |
|---|---|---|
| 25% | 3 | 0.0% |
| 50% | 6 | 16.7% |
| 75% | 10 | 30.0% |
| 100% | 13 | 23.1% |

## Coverage diagnostic: human GO and PIVOT items

Why did the item not reach a verdict that could be GO? Causes come from the card's abstention reasons.

| item | human | system | scored dims | missing of the five GO dimensions: cause |
|---|---|---|---|---|
| L001 | GO | INSUFFICIENT_EVIDENCE | 3 | demand_pain: model_or_gate_no_evidence; competition: invalid_evidence_ids; differentiation: model_or_gate_no_evidence |
| L002 | PIVOT | NO-GO | 1 | demand_pain: invalid_evidence_ids; competition: model_or_gate_no_evidence; differentiation: model_or_gate_no_evidence; feasibility: invalid_evidence_ids; risk: claim_removed |
| L003 | PIVOT | INSUFFICIENT_EVIDENCE | 0 | demand_pain: model_or_gate_no_evidence; competition: invalid_evidence_ids; differentiation: invalid_evidence_ids; feasibility: claim_removed; risk: claim_removed |
| L010 | PIVOT | NO-GO | 4 | demand_pain: model_or_gate_no_evidence; risk: invalid_evidence_ids |
| L011 | GO | INSUFFICIENT_EVIDENCE | 0 | demand_pain: invalid_evidence_ids; competition: model_or_gate_no_evidence; differentiation: model_or_gate_no_evidence; feasibility: model_or_gate_no_evidence; risk: invalid_evidence_ids |
| L024 | PIVOT | PIVOT | 5 | demand_pain: claim_removed |
| L025 | PIVOT | INSUFFICIENT_EVIDENCE | 2 | demand_pain: model_or_gate_no_evidence; differentiation: invalid_evidence_ids; risk: invalid_evidence_ids |
| L026 | GO | INSUFFICIENT_EVIDENCE | 3 | demand_pain: claim_removed; differentiation: claim_removed; risk: invalid_evidence_ids |
| L028 | PIVOT | INSUFFICIENT_EVIDENCE | 0 | demand_pain: model_or_gate_no_evidence; competition: invalid_evidence_ids; differentiation: model_or_gate_no_evidence; feasibility: claim_removed; risk: claim_removed |
| L029 | PIVOT | INSUFFICIENT_EVIDENCE | 3 | demand_pain: model_or_gate_no_evidence; feasibility: claim_removed; risk: invalid_evidence_ids |
| L032 | PIVOT | NO-GO | 1 | demand_pain: model_or_gate_no_evidence; competition: claim_removed; differentiation: model_or_gate_no_evidence; risk: invalid_evidence_ids |
| L046 | GO | NO-GO | 2 | demand_pain: claim_removed; competition: claim_removed; differentiation: claim_removed; risk: invalid_evidence_ids |
| L047 | GO | INSUFFICIENT_EVIDENCE | 2 | differentiation: claim_removed; feasibility: claim_removed; risk: invalid_evidence_ids |
| L048 | GO | PIVOT | 5 | risk: invalid_evidence_ids |
| L049 | PIVOT | INSUFFICIENT_EVIDENCE | 1 | competition: invalid_evidence_ids; differentiation: model_or_gate_no_evidence; feasibility: claim_removed; risk: invalid_evidence_ids |
| L050 | GO | NO-GO | 3 | competition: claim_removed; differentiation: claim_removed; risk: invalid_evidence_ids |
| L051 | PIVOT | INSUFFICIENT_EVIDENCE | 3 | demand_pain: invalid_evidence_ids; competition: claim_removed; risk: claim_removed |
| L052 | PIVOT | INSUFFICIENT_EVIDENCE | 2 | demand_pain: claim_removed; competition: claim_removed; differentiation: claim_removed; risk: claim_removed |
| L055 | PIVOT | INSUFFICIENT_EVIDENCE | 3 | competition: claim_removed; differentiation: claim_removed; risk: claim_removed |
| L056 | PIVOT | NO-GO | 4 | competition: claim_removed; differentiation: claim_removed |
| L057 | GO | PIVOT | 5 | competition: claim_removed |
| L058 | PIVOT | NO-GO | 5 | competition: claim_removed |
| L059 | GO | INSUFFICIENT_EVIDENCE | 2 | demand_pain: invalid_evidence_ids; competition: model_or_gate_no_evidence; risk: invalid_evidence_ids |
| L061 | PIVOT | NO-GO | 4 | differentiation: claim_removed |
| L062 | GO | INSUFFICIENT_EVIDENCE | 3 | demand_pain: model_or_gate_no_evidence; competition: claim_removed; differentiation: claim_removed |
| L063 | PIVOT | PIVOT | 5 | risk: claim_removed |

Causes summed over those items: claim_removed 35, invalid_evidence_ids 23, model_or_gate_no_evidence 18.

Of the 26 human GO or PIVOT items, 14 are answered INSUFFICIENT_EVIDENCE and 8 NO-GO. The most common cause of a missing dimension is `claim_removed` (35 of 76). `claim_removed` means the critic (M12) deleted a score whose quote did not support it; `invalid_evidence_ids` means the scorer cited ids that are not in the evidence it was shown; `model_or_gate_no_evidence` means the model said there was no evidence. So the bottleneck is split between the scorer model, the critic and the corpus. This script cannot say how many removals were right (the earlier hand reads found both right and wrong removals), so it cannot separate those three.

## Stability: first run versus repeat (same model, same configuration)

- Items repeated: 10 (only items that were PIVOT in the first run, so this is a selected sample and overstates instability).
- Same verdict: 7/10 = 70.0% (95% 39.7% to 89.2%); verdict changed: 3.
- Transitions: {'PIVOT->PIVOT': 7, 'PIVOT->NO-GO': 1, 'PIVOT->GO': 2}.
- GO appeared in the repeat for: L044 (human NO-GO), L057 (human GO).
- Not done: temperature-0 comparison, median-of-three self-consistency, oracle-evidence ablation (issue #371 items 3 and 4); they need new runs.

# Evaluation metrics, regenerated from `eval/results/run74-localfirst-2026-12-06/20261206T084217Z.json`

Items: 45 valid of 45 (0 errors). Scorer calls: {'hosted-gemini': 71, 'scorer-lora@v1': 199}. Tag 7e0c101. Dimensions scored: 89. Labels: 45 human-reviewed.

## Confusion matrix (rows human, columns system)

| human \ system | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE | total |
|---|---|---|---|---|---|
| GO | 0 | 0 | 0 | 3 | 3 |
| PIVOT | 0 | 2 | 2 | 4 | 8 |
| NO-GO | 0 | 2 | 10 | 11 | 23 |
| INSUFFICIENT_EVIDENCE | 0 | 0 | 2 | 9 | 11 |

## Per class

| class | support | predicted | recall | precision | F1 |
|---|---|---|---|---|---|
| GO | 3 | 0 | 0/3 (0.0%) | no predictions | 0.00 |
| PIVOT | 8 | 4 | 2/8 (25.0%) | 2/4 (50.0%) | 0.33 |
| NO-GO | 23 | 14 | 10/23 (43.5%) | 10/14 (71.4%) | 0.54 |
| INSUFFICIENT_EVIDENCE | 11 | 27 | 9/11 (81.8%) | 9/27 (33.3%) | 0.47 |

Balanced accuracy (mean recall over classes with support): 37.6%. Macro-F1: 0.34.

**GO recall 0 of 3; GO precision 0 of 0 predictions (the system never said GO, so precision is undefined and "0 false GO" is vacuous).**

## Against the constant answer

- Agreement: 21/45 = 46.7% (95% 32.9% to 60.9%).
- Always NO-GO: 23/45 = 51.1% (95% 37.0% to 65.0%).
- McNemar exact, system versus always-NO-GO: system right and constant wrong 11, constant right and system wrong 13, two-sided p = 0.839.
- Kappa system versus human: 0.214.

## Coverage and selective accuracy

- Coverage (verdict other than INSUFFICIENT_EVIDENCE): 18/45 = 40.0% (95% 27.0% to 54.5%).
- Accuracy on the answered subset: 12/18 = 66.7% (95% 43.7% to 83.7%).
- Items by number of scored dimensions (0 to 6): [14, 8, 8, 5, 3, 4, 3]; mean 1.98.

## Risk-coverage curve (answered items ranked by confidence, most confident first)

| coverage of answered items | items | accuracy |
|---|---|---|
| 25% | 1 | 0.0% |
| 50% | 2 | 0.0% |
| 75% | 3 | 33.3% |
| 100% | 4 | 50.0% |

## Coverage diagnostic: human GO and PIVOT items

Why did the item not reach a verdict that could be GO? Causes come from the card's abstention reasons.

| item | human | system | scored dims | missing of the five GO dimensions: cause |
|---|---|---|---|---|
| L001 | GO | INSUFFICIENT_EVIDENCE | 2 | demand_pain: claim_removed; differentiation: claim_removed; risk: claim_removed |
| L002 | PIVOT | NO-GO | 1 | demand_pain: invalid_evidence_ids; competition: model_or_gate_no_evidence; differentiation: model_or_gate_no_evidence; feasibility: invalid_evidence_ids; risk: claim_removed |
| L003 | PIVOT | INSUFFICIENT_EVIDENCE | 1 | demand_pain: model_or_gate_no_evidence; competition: claim_removed; differentiation: claim_removed; feasibility: claim_removed; risk: claim_removed |
| L010 | PIVOT | PIVOT | 5 | differentiation: claim_removed |
| L011 | GO | INSUFFICIENT_EVIDENCE | 0 | demand_pain: claim_removed; competition: claim_removed; differentiation: claim_removed; feasibility: claim_removed; risk: claim_removed |
| L024 | PIVOT | PIVOT | 6 | none missing |
| L025 | PIVOT | INSUFFICIENT_EVIDENCE | 4 | demand_pain: claim_removed |
| L026 | GO | INSUFFICIENT_EVIDENCE | 1 | competition: claim_removed; differentiation: claim_removed; feasibility: claim_removed; risk: claim_removed |
| L028 | PIVOT | INSUFFICIENT_EVIDENCE | 0 | demand_pain: invalid_evidence_ids; competition: invalid_evidence_ids; differentiation: model_or_gate_no_evidence; feasibility: invalid_evidence_ids; risk: claim_removed |
| L029 | PIVOT | INSUFFICIENT_EVIDENCE | 2 | demand_pain: claim_removed; feasibility: claim_removed; risk: invalid_evidence_ids |
| L032 | PIVOT | NO-GO | 2 | demand_pain: model_or_gate_no_evidence; differentiation: model_or_gate_no_evidence; risk: invalid_evidence_ids |

Causes summed over those items: claim_removed 22, invalid_evidence_ids 7, model_or_gate_no_evidence 6.

Of the 11 human GO or PIVOT items, 7 are answered INSUFFICIENT_EVIDENCE and 2 NO-GO. The most common cause of a missing dimension is `claim_removed` (22 of 35). `claim_removed` means the critic (M12) deleted a score whose quote did not support it; `invalid_evidence_ids` means the scorer cited ids that are not in the evidence it was shown; `model_or_gate_no_evidence` means the model said there was no evidence. So the bottleneck is split between the scorer model, the critic and the corpus. This script cannot say how many removals were right (the earlier hand reads found both right and wrong removals), so it cannot separate those three.

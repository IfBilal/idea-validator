# ADR-013: the proxy tuning proposal (t2/w2) is recorded, not applied

Status: accepted, 2026-11-29. Owner: Dev B (verdict tuning).

## Context
`eval/results/proxy-teacher-2026-11-29.*` (#175) ran the pure M11 tuner over the 74 labelled ideas using
scores from a 7B teacher model on BM25 evidence, because the full-system run (`docs/TUNING_RUNBOOK.md`) needs a
cluster session and about 1.1M LLM tokens. The tuner recommends `T_go` 70 to 80, `T_no` 50 to 55, weights
unchanged (`t2`/`w2`): held-out cost 70 to 52, false GO 4 to 0. Labels are Bilal's human labels; scores are an AI's.

## Decision
Do **not** change `config/verdict.yaml`. Keep `t1`/`w1`. The proposal stays in the repository and the report as
a labelled proxy result.

## Why
- The scores are not the production scorer's scores (different model, different evidence source). A threshold
  tuned on one score distribution does not transfer by assumption to another.
- Agreement is 0.30 before and 0.32 after (kappa 0.14 to 0.15). The gain is almost all fewer false GOs from a
  stricter `T_go`; the larger problem is the scorer (NO-GO recall 0.06: it scores bad ideas too high), and a
  threshold change would hide that instead of fixing it.
- 74 items, 10 of them GO, is small; five-fold CV is a sanity check, not proof.
- Changing live thresholds invalidates cached verdicts, golden vectors, UI fixtures and the registry; that cost
  is only worth paying for a measured improvement on the real system.

## Consequences
- The report states the proxy before/after plainly and says the live thresholds are unchanged.
- To apply later: run the full evaluation (runbook), `make tune`, and if it still recommends a change, bump
  `thresholds_version`/`weights_version`, regenerate the golden vectors and UI fixtures, update the registry,
  run `verdict-guardian`, then re-run for the after column. No model ever decides a verdict either way.

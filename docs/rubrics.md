# Rubrics (the files live in rubrics/)

One file per dimension and version: `<dimension>@v<N>.yaml`. Files are append-only: a change is a new
version file, registered in `registry.lock.json` (`scripts/check_registry.py` fails CI otherwise), and the
verdict records which version it used.

- `@v1`: the anchors, feature prior and evidence rule that the live system pins today
  (`config/verdict.yaml` `rubric_versions`, `services/validators/.../config.py`).
- `@v2`: identical to v1 except `examples`: one worked example per level 0..5 for every dimension, with real
  cards from the knowledge-base snapshot (verbatim quotes, checked by
  `services/validators/tests/unit/test_rubric_examples.py`). The examples are documentation; the scorer prompt
  uses the anchors, so v2 scores the same as v1. The live pin moves to v2 together with the verdict tuning run
  (new `rubric_set`, regenerated golden vectors and UI fixtures, new evaluation): switching earlier would only
  invalidate cached verdicts.
- In feasibility and learning examples the hours are part of the example's profile (a planner estimate), not
  evidence from the knowledge base.

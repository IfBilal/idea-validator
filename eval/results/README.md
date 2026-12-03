# Evaluation outputs (eval harness, retrieval, fine-tune comparison, drift). Summaries committed; large raw files on PVC.

**INVALID RUNS (issue #259):** `20261202T192928Z.*` and `20261203T043158Z.*` hold no dimension scores (the Gemini free tier allowed 20 requests a day). They are kept as a record only; `python -m evaluation.cli tune` now refuses them (exit 1, `invalid_run`).

# Audit C: tests, CI/CD, data and label integrity
Repo: /tmp/aud_main (IfBilal/idea-validator main, detached). Mutations ran in /tmp/aud_c_copy. Harness: /tmp/aud_c_mut.py, /tmp/aud_c_mut2.py.
Caveat: running `uv run` in /tmp/aud_main created a git-ignored `.venv` there (no tracked file touched; `git status` clean).

## Findings

### C1 (Medium) Timing tests fail on an ordinary busy machine; the cited redaction test is already at its limit
Evidence. `libs/common/tests/test_redaction_corpus.py::test_redaction_is_linear_on_adversarial_strings[eyJeyJx120000]` asserts `process_time() < 0.5`. It already uses CPU time, not wall clock, but the margin is nil. On this box (load average about 20 from other auditors) I ran the file 5 times and 4 failed. Measured CPU time for `redact` plus `scrub_pii` on `"eyJ"*40000` was 0.37 to 0.57 s over three direct calls. With 24 busy-loop processes on 12 cores, a combined run of the timing tests failed 4 tests:
```
FAILED libs/common/tests/test_redaction_corpus.py::...[eyJeyJx120000]
FAILED services/agentops/tests/unit/test_agentops_sanitize.py::test_many_small_strings_are_bounded_too   (wall 0.5 s)
FAILED jobs/ingestion/tests/test_ingest_review.py::test_hostile_text_maps_in_well_under_a_second[text4]  (1.17 s vs 1.0)
FAILED jobs/ingestion/tests/test_ingest_review.py::test_hostile_text_maps_in_well_under_a_second[text5]
```
Other tight wall-clock asserts: `libs/common/tests/test_trace_sink.py:89` (<0.5 s), `test_agentops_sanitize.py:97,103,110` (<0.5 s), `test_injection.py:97,105` (<2/3 s), `services/tools/tests/component/test_fetch_service.py:456`, `services/kb/tests/unit/test_chunking.py:91`. They run in `unit-tests` on shared GitHub runners, so expect intermittent red PRs.
Note on the 0.4 to 0.57 s measurement: it was taken under contention, so it is an upper bound. The idle figure is not established. The 0.38 s test duration seen in one run is closer to idle.
Fix. Do not assert absolute time. Compare the cost at n and 4n and require a ratio below about 8 (a linear-versus-quadratic check), or take the best of 3 runs with a limit of 5x the observed idle cost.

### C2 (Medium) Fine-tune leakage guard is a char-level ratio on idea text only
`jobs/finetune/src/finetune/split.py::assert_no_overlap` rejects only id equality or `SequenceMatcher` ratio >= 0.9 on normalised `idea_text` (checked against `labelled_set.jsonl` and `candidates.jsonl`; both are included by `dataset.py` main, which is good). Light paraphrases get through. I took L001 and wrote two paraphrases: ratio 0.767 and 0.667, both below 0.9 and so accepted. `candidates.py` generates "paraphrased user-style ideas", and both pipelines draw on the same KB cards, so topical near-duplicates of eval ideas are plausible. Profile twins (the same idea with different profiles) are caught only because the text is identical.
I did not find a path that actually builds a leaking training set. The data dir `jobs/finetune/data` is git-ignored and absent, so I could not test real drafts. This is a weak-guard finding, not a demonstrated leak.
Fix. Add an embedding or token-set (Jaccard/TF-IDF cosine) check with a lower threshold, e.g. 0.6. Also exclude training ideas that cite the same evidence-card set as an eval item. `synthetic.py::main` skips the overlap check entirely; that is acceptable only while the output is git-ignored and used for smoke runs.

### C3 (Low-Med) The committed final label set is not pinned by any test
`labelled_set.jsonl` is the gold set for evaluation and tuning. No test loads the real file; every reference in tests is a `tmp_path` fixture. The 74 rows, the 10/36/16/12 counts, `category`/verdict consistency and "final verdict == Bilal's column" are not asserted anywhere. `test_draft_card_ids_exist_in_snapshot` calls `pytest.skip("snapshot missing")`, but the snapshot is committed, so that skip is dead.
Today the file is correct (checked below). Add one test that runs `load_labelled(real_path)` and asserts n==74, each verdict >= 10, ids unique and `resolved_by` values in an allowed set.

### C4 (Low) Provenance schema is thin on the final set, and the `taimoor` key is misleading
- The final `labelled_set.jsonl` rows carry no `human_reviewed` and no `labelled_by`. `jobs/evaluation/src/evaluation/labelled.py:94` defaults a missing `human_reviewed` to **True**, and the tuner only refuses rows where it is False. So an AI-only set that omits the field would be treated as human. Today this is safe because the final set is Bilal's verdicts. The `ai.jsonl` and `ai_blind.jsonl` sets do set `human_reviewed: false`, and the tuner refuses them (not re-tested here).
- `labels: {"bilal": ..., "taimoor": ...}`: the `taimoor` value is the blind AI subagent. I verified `taimoor == ai_blind` verdict-for-verdict on all 74. The disclosure is only in the free-text `notes` and `second_labeller`. Any tool that computes "inter-annotator agreement" from `labels` would report a human-human kappa. Rename the key to `ai_blind`, or add `labels_by`.
- Effective sample size: 74 rows, 67 distinct idea texts, because profile twins are counted separately (3 twin groups have different verdicts per profile, as intended). GO has exactly 10 rows, the stated minimum; one wrong GO moves its per-class rate by 10 points.
Fix. Write `human_reviewed` and `labelled_by` explicitly on every row. Make the loader's default `False` for rows with no field.

### C5 (Low) CI steps that cannot fail, and unpinned actions
`.github/workflows/pr-checks.yml`
- Line 144: `uvx pip-audit --strict || true`. This step can never fail. The comment says "make blocking once deps settle (P2)". Trivy scans CRITICAL only, so HIGH advisories are never gated anywhere.
- Mutable action tags: `actions/checkout@v4`, `astral-sh/setup-uv@v6`, `actions/setup-node@v4`, `actions/cache@v4`, `docker/*@v3/@v6`, `gitleaks/gitleaks-action@v2` (runs with `GITHUB_TOKEN`) and `wagoid/commitlint-github-action@v6`. Only trivy-action is SHA-pinned. `gitleaks-action` and `wagoid` are third-party and run with repo read access. `uvx pip-audit`, `--with pyyaml`, the `kube-linter` image and `kubeconform` are unpinned or tag-pinned only.
- The `manifests` and `registry` jobs use `uv run --no-project --with pyyaml` with no lock, so a new PyYAML release can change CI behaviour.
- No coverage threshold: `--cov --cov-report=term` prints a number and never gates.
- Workflow triggers on `pull_request` only. Nothing runs on push to main. The `Jenkinsfile` has Build, Push, Deploy, Smoke and Eval stages but **no lint or test stage**, so a direct or admin push to main deploys untested code. Branch protection could not be checked from the repo (see "Not checked").
- Retrieval gate path filter (`^(services/kb/|libs/common/|config/|eval/|data/snapshots/|uv.lock|pyproject.toml)`) looks adequate. It omits `jobs/` and `prompts/`, but neither affects retrieval. The job succeeds without running when nothing matched, so it is safe as a required check. `eval/retrieval` tests are not in `unit-tests` by marker, but the non-`retrieval`-marked ones (label/snapshot hygiene and the shuffled-ranker mutation test) do run there.

### C6 (Low) Mutation survivors (see table): "cookie" key redaction, and the real Lua budget script
- M13: removing `cookie` from `_SENSITIVE_KEY` (dict-key redaction) survived the whole unit suite. No test passes a `{"cookie": ...}` dict. The free-text `Cookie:` pattern is a separate regex and is covered.
- M9: the `RESERVE_SCRIPT` Lua (the bonus-cost cap) is exercised in unit CI only through `EmulatedRedis`, a Python re-implementation. A Lua-only bug survives `unit-tests`. It would be caught by `integration-tests` (testcontainers, `real` param). I did not run those (Docker not used).

### C7 (Info) Evaluation gate has never produced a result
`eval/results/` holds only retrieval and resource-measurement JSON. There is no `baseline.json` and no timestamped agreement result. `make eval-gate` exits 2 by design, and the Jenkins nightly Eval stage is off unless `EVAL_NIGHTLY=true`. So "agreement with human labels" for the real engine has not been measured. PROGRESS.md already lists "the tuning run" as not built; this is just confirmation.

## Mutation table
Each mutation was applied to a scratch copy, one at a time, and the relevant package tests ran with `python -m pytest -x -m "not integration"`. Note: `uv run pytest` in the copied tree used the original's shebang and imported /tmp/aud_main; my first batch of results was discarded and redone with `python -m pytest`.

| # | Target | Mutation | Result |
|---|---|---|---|
| M1 | verdict engine.py evidence gate | `n_sources < min` to `<=` | CAUGHT test_gates::test_evidence_gate_edge_three_sources_two_platforms_passes |
| M2 | engine floor dims | `DIMS[:5]` to `DIMS` (learning floor) | CAUGHT golden vector "learning below floor does NOT breach" |
| M3 | engine T_go boundary | `>= T_go - EPS` to `> T_go + EPS` | CAUGHT golden "score exactly 70.0 -> GO" |
| M4 | engine challenge cap | remove `min(..., score_max)` | CAUGHT test_challenge::...capped_at_a_one_point_score_drop |
| M5 | engine feasibility edge | `> available+EPS` to `>= available-EPS` | CAUGHT test_gates::...effort_equal_to_available_passes |
| M6 | engine duplicate override | `>=` to `>` | CAUGHT test_gates::...overridden_at_differentiation_three |
| M19 | verdict_builder.missing_items | `-` to `+` | CAUGHT test_verdict_api::test_insufficient_evidence_says_what_is_missing |
| M20 | engine confidence | remove `min(1.0, ...)` cap | CAUGHT test_sources_beyond_five_do_not_raise_confidence |
| M21 | engine shift_weights | non-proportional redistribution | CAUGHT golden "PDF worked example" |
| M22 | engine abstention | `if False and abstained` | CAUGHT test_verdict_api::test_abstention_is_reported... |
| M7 | budget.exceeded_fields | steps `>` to `>=` | CAUGHT test_budget::test_check_passes_exactly_at_every_limit |
| M8 | budget.claim_step | `free=paid` to `free=True` | CAUGHT test_budget_recovery::...never_charged_is_charged[emulated] |
| M9 | budget RESERVE_SCRIPT (Lua) | drop `cost_bonus_usd` from cap | **SURVIVED** unit suite (emulator is Python; only integration job can catch it; not run) |
| M10 | gateway JWT | audience not verified | CAUGHT test_gateway_security::test_wrong_issuer_audience_or_subject_is_refused[changes1] |
| M14 | gateway JWT | issuer not checked | CAUGHT same test [changes0] |
| M11 | gateway JWT | `verify_exp: False` | CAUGHT test_every_endpoint_rejects_bad_credentials[expired-...] |
| M15 | gateway JWT | subject UUID check removed | CAUGHT ...[subject not a uuid-...] |
| M16 | critic approval.decide | `projected <= threshold` to `<` | CAUGHT test_critic_approval::test_validate_run_boundaries[0.03-0.02-proceed] |
| M17 | critic approval ceiling | ceiling x10 | CAUGHT test_critic_api::test_approval_multiplier_comes_from_settings |
| M12 | redaction | Bearer pattern removed | CAUGHT test_logging::test_secrets_never_reach_the_log |
| M13 | redaction | `cookie` dropped from sensitive keys | **SURVIVED** (no test passes a cookie dict key) |
| M18 | injection patterns | `forget_everything` removed | CAUGHT test_injection::test_known_attacks_are_detected[forget everything...] |

Result: 22 mutants, 2 survivors (M9 expected from the Lua/emulator split, M13 a real small gap). The verdict engine is well pinned. Its golden vectors regenerate byte-identically from `eval/verdict/reference_engine.py` (`python -I eval/verdict/reference_engine.py` in the copy left `git status` clean) and `services/verdict` reproduces all 24 exactly. M10 as first written was an invalid mutant (it broke every token) and was redone.

## Checked and clean
- Label set. 74 rows, 74 unique ids, verdicts GO 10 / PIVOT 16 / NO-GO 36 / INSUFFICIENT_EVIDENCE 12, matching LABELLING_RECORD and PROGRESS. Final verdict equals Bilal's column on all 74. Agreement between the two columns is 33 and `resolved_by` is split 33 agreement / 41 "bilal wins", exactly as documented.
- Recomputed kappa and agreement from the files (my own Cohen implementation), all match the record: Bilal vs Claude AI 0.554 (41/74), kappa 0.381; Bilal vs blind AI 0.446 (33/74), kappa 0.268; blind vs AI second pass 0.662 (49/74), kappa 0.476; AI-pass counts 28/26/10/10; blind INSUFFICIENT count 51 (12+17+14+8). The confusion matrices in the record agree with the `labels` field. One unverified item: "vs unrevised draft 0.554/0.391": the draft file uses a different schema (`draft_verdict`) and my quick comparison used the wrong key, so I did not recompute it.
- The disclosure is honest: the record and PROGRESS.md say "one human plus an AI second labeller". Every place I grepped says so.
- `scripts/check_registry.py`: "registry: ok, 29 entries match registry.lock.json". All 27 tracked prompt, rubric and config files map to entries (some versions are historical).
- Retrieval: `baseline.json` (27 queries, hybrid+rerank recall@5 0.6058, MRR@10 0.8374) equals `eval/results/retrieval-2026-11-29.json` exactly, which is expected for a re-baseline. The earlier results (24 queries) differ because queries were added. Baseline note says it was re-baselined on 2026-11-29. The gate tests include a shuffled-ranker self-test that proves the gate can fail. Tolerance 0.02 on 27 queries is statistically loose (one query shifts recall by about 0.04); say so in the report, not a defect.
- Tracked files: no `.env` (only `.env.example`), no keys, weights, kubeconfigs, db files or archives; secret-regex grep across all tracked files found nothing; no personal e-mail addresses. The snapshot contains GitHub repo names and `u/` strings that are package names, no e-mails. Largest 20 tracked files, in bytes: `data/snapshots/cards-20261127.jsonl.gz` 589,176; `docs/source/Project.pdf` 508,010; `docs/screenshots/03-merge-conflict-pr.png` 507,899; `docs/screenshots/14-ui-verdict-card.png` 384,695; `docs/harness/figure1_architecture_from_pdf.png` 330,542; `docs/screenshots/02-pr-required-checks.png` 321,516; `docs/source/Project_Guide.pdf` 285,418; `uv.lock` 279,156; `docs/harness/guide_fig1_data_model_from_pdf.png` 231,088; `docs/screenshots/25-hpa-scaling.png` 224,396; `docs/harness/guide_fig2_cicd_from_pdf.png` 222,704; `docs/harness/figure4_verdict_flow_from_pdf.png` 221,348; `docs/harness/figure2_3_workflows_from_pdf.png` 212,017; `docs/screenshots/05-gha-failing.png` 211,269; `docs/screenshots/04-gha-green.png` 201,006; `docs/harness/guide_fig3_k8s_from_pdf.png` 195,674; `docs/screenshots/08-pods-running.png` 189,405; `services/ui/package-lock.json` 175,659; `docs/screenshots/18-trace.png` 129,434; `docs/screenshots/11-netpol-test.png` 110,684. Nothing over 0.6 MB, 1,132 tracked files. Screenshots could contain secrets visually; I did not view them.
- CI scripts: `install_trivy.sh` verifies sha256 of the pinned release. No `set -x`, no echo of secrets or `curl | sh` in `scripts/`. `check_eval.sh` fails closed (exit 2 without a baseline or results). Jenkins credentials come from `withCredentials` and a kube-context guard. Trivy pins to a commit SHA.
- Tests that cannot fail: AST scan of 6,811 test functions found 70 without an `assert`/`raises`; the ones I looked at are "does not raise" tests (boundary accepted, sink failure never raises). No `assert True`, no `or True`, no `xfail`. Skips are limited to: `make`, `kubectl` and `git` availability, live-LLM tests behind a key (`services/*/tests/live`) and the dead snapshot skip in C3. The `skipif(kubectl is None)` test (`test_the_dev_overlay_builds`) is also covered by CI `manifests`.
- Fine-tune split: grouped by idea, deterministic, compared against both `labelled_set.jsonl` and `candidates.jsonl`; `main` refuses an empty labelled set; Reddit text is refused as a source.

## Not checked
- GitHub-side settings: branch protection and the list of required checks, secret scanning, whether gitleaks actually has a licence in this org. The repo cannot tell me.
- The `integration` and `retrieval` marked tests (Docker/testcontainers, FastEmbed model download) were not run.
- The fine-tune data directory and the real drafts, so no actual overlap measurement; the `smoke*.json` runs; Kaggle outputs.
- `services/ui` tests and mutations; the scouts, ideation, analyst, KB and tools services (only test-pattern scans); sanitiser mutations beyond the redaction and injection patterns; the critic's claim/entailment/competitor logic.
- Screenshots and PDFs for embedded secrets or personal data; git history for previously committed secrets.
- Whether the idle CPU time of the redaction test is below 0.5 s on a quiet machine (the box was loaded by other audits).
- The "vs unrevised draft" agreement figure (0.554 / 0.391).

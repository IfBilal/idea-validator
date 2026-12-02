# Verdict tuning runbook (P10)

Everything the tuning needs is merged: the labelled set (`eval/labelled/labelled_set.jsonl`, 74 items, final
verdicts are Bilal's human labels, second labeller is an AI and is recorded as such), the tuning-case pipeline,
`make tune`. What is left is **one real evaluation run on the cluster with LLM budget**, then applying the result.

## Why it cannot be a single quick run on the free tier
One real verdict costs about 15k LLM tokens, so 74 items cost about 1.1M. A free Groq model allows about 200k
tokens a day (each model has its own cap, see `config/llm.yaml`). Choose one:
- **Paid key** (cheapest, one session): put it in `.env` as `GROQ_API_KEY`, `make secrets`, restart the tools
  Deployment; then Option A.
- **Free tier over several days**: Option B, a day at a time.

## Option A, one run in the cluster
```
make k8s-up && make images && make deploy && make seed     # if the cluster is not already up
make eval                    # runs the Job, saves eval/results/<ts>.json, gates on baseline.json
make eval-results            # saves <ts>.json AND <ts>.cases.jsonl (the Job prints its cases in the log)
make tune                    # prints the proposal from the newest .cases.jsonl
```
(`make eval-results` saving the cases is new: before it, the cases file stayed inside the pod.)

## Option B, a batch a day from the host (resumable)
The Job's progress file lives in the pod, so a multi-day run is driven from the laptop that hosts the cluster, with
the progress kept in `eval/results/`:
```
export EVAL_USER=... EVAL_PASSWORD=...        # the eval account (same values as the app-secrets Secret)
uv run python -m evaluation.run --base-url http://127.0.0.1/api --out eval/results --resume --limit 12 \
    --max-total-cost-usd 0.5
```
On the free tier add `--concurrency 1`: the default (4 items at once) queues the scorers behind the 7,500 tokens-per-minute
pacing of M5, they time out and every dimension abstains ("scorers failed after retries"), which wastes the day's tokens (found on
2026-12-02). One item takes about 3 to 5 minutes that way.

Run it daily with a higher `--limit` (12, 24, 36, ...); `--resume` skips ids already in
`eval/results/progress.jsonl`. When all 74 are done the last run writes the final `<ts>.json` and `<ts>.cases.jsonl`.
Check the base URL with `curl http://127.0.0.1/api/health` first.

## After the run (the "before" matrix)
1. `make tune` and read the proposal. It refuses to propose from non-human-reviewed cases (ours are human
   reviewed; the AI second labeller never decides a verdict).
2. Save the before numbers from `eval/results/<ts>.json` (agreement, kappa, false-GO count, confusion matrix) into
   `docs/report/REPORT.md` section 3 ("Before" column).
3. If the proposal is a change: edit `config/verdict.yaml` with new `thresholds_version` / `weights_version`
   (`scripts/check_registry.py --update` registers it), write an ADR (`/adr`), run `verdict-guardian`, update golden
   vectors via `eval/verdict/reference_engine.py`, open a PR.
4. Move the live rubric pin to v2 in the same PR (`rubric_set: r2`, `rubric_versions` `@v2`,
   `DEFAULT_RUBRIC_VERSIONS` 2; regenerate `eval/verdict/test_vectors.json` and the UI fixtures
   `eval/verdict/make_ui_fixtures.py`). v2 only adds worked examples, so scoring is unchanged.
5. Rerun the evaluation for the "After" column; fill the table; keep both result files in `eval/results/`.

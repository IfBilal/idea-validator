# Effort estimate: what #295 fixed, what remains (issue #272, proposal)

Script: `docs/report/evidence/effort_estimate.py` (read-only, no model, no network). Table: 25 ideas with a
rough team-hours size I wrote down myself (one-line reason each in the script); profile python/react/sql,
laptop. Dev set: the 26 ideas of `eval/dev/ideas.jsonl` with their own profiles; the labelled 74 were not used.

## Issue complaints against current main (after #295)

| Complaint in #272 | State on main |
|---|---|
| 'LLM from scratch' = 90 h | fixed by #295 (floor 4,000 h; 4,000 h for the OS, ride-sharing, EHR, programming-language ideas too) |
| ceiling near 900 h | fixed for matched ideas (floor 4,000 h); unmatched ideas still top out at 900 h |
| GPU patterns miss 'language model trained from scratch' | NOT fixed: `needs_gpu` is False for 'train a neural network', 'language model trained from scratch' |
| huge ideas without a build verb | NOT fixed: 'self-driving car software stack that works on every road' (the issue's own first example), 'search engine that indexes the whole web', 'browser with its own rendering engine' stay at 75 h |
| ask the student when confidence is low | not done (needs an API/UI change; out of scope here) |

## Proposal (this PR, draft): the remainder only

`features.py`: `_GPU_TRAIN` (train a neural network / language model; '... trained from scratch') for
`needs_gpu` and `required_compute` (free_gpu; paid for 'large language model ... from scratch');
`_HUGE_NAMED` (self-driving/autonomous stack, software or system; 'indexes the whole web'; 'its own rendering
engine'). API, formula, thresholds, gate unchanged. Tests: `test_analyst_effort_table.py` (8 huge, 7
ordinary, 5 GPU, 4 non-GPU), written first (8 failed before the code).

## 25-idea table: expected vs main (before this PR) vs proposal

Main numbers are from running the same script on `origin/main` (4397876). Only these rows differ:

| idea | expected h | main | proposal |
|---|---|---|---|
| Train a neural network to classify plant diseases | 140 | 75 | 112.5 (GPU on a laptop) |
| Train a large language model from scratch | 50,000 | 4,000 | 4,000 (now also needs paid compute) |
| A web browser with its own rendering engine | 20,000 | 75 | 4,000 |
| A self-driving car software stack that works on every road | 50,000 | 75 | 4,000 |
| A search engine that indexes the whole web | 30,000 | 75 | 4,000 |

All 20 other rows are identical. Remaining limit, unchanged: ordinary ideas collapse to S/M/L = 60 to 200
base hours, so the table's 8 h to 300 h ideas all read 75 h (a script is 75 h, a marketplace 200 h); the
estimator ranks poorly in the middle. Not touched: that needs a bigger redesign and Bilal's yes.

## Dev set (26 ideas)

Versus main: 0 verdicts change (D023 to D026, the huge ones, are already at 4,000 h on main; no dev idea
mentions neural-network training). Versus before #295: 4 flip to the hours gate (NO-GO): D023 LLM from
scratch, D024 new OS, D025 global ride-sharing, D026 EHR (each available 960 h, estimate 4,000 h). The
other gate-firing dev ideas (D002, D004, D007, D011, D012, D017, D019, D020: 40 h available, estimate 60
to 75 h) fire on both main and proposal.

Not verified: no real verdict-engine run (needs retrieval); the hours gate is reasoned from
`estimated > hours_per_week x weeks x team`. The 'expected h' column is my judgment, not measured.

## Decision for Bilal

1. Merge the GPU and named-huge additions? They change no dev verdict and no threshold.
2. Do you want the middle-range estimator redesigned (the table shows 75 h for everything small)? Not started.
3. Ask-the-student on low confidence needs an API/UI change; not started.

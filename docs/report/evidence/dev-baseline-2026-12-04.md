# Development-set baseline on the deployed build, 2026-12-04

Files: `eval/results/dev-baseline-kaggle-2026-12-04.json` (summary and rows) and `.rows.jsonl`. Set:
`eval/dev/ideas.jsonl` (26 ideas, never the 74 labelled ones). Image tag `286fc56` (main); no code of
the scoring path differs from main except the fallback config below.

**How it was run, so the numbers can be judged.**
- Scorer: `hosted-kaggle` = Qwen2.5-14B-Instruct-AWQ served by vLLM on a free Kaggle GPU kernel
  behind a cloudflared tunnel, reached through the M5 proxy like any provider. The alias, its key
  and the tunnel host were added to the **live cluster** by hand (ConfigMap, Secret and a hosts
  entry on the tools pod, because one of the tunnel's two IPv4 edge addresses does not connect from
  this network). None of it is in git: the tunnel URL changes every session. Fallbacks of the
  alias: hosted-qwen, hosted-gemini-flash, hosted-zai. Alias timeout 100 s, 2 concurrent calls.
- The critic's judge and the other agents used their normal Groq aliases (config l14, #308).
- Rule files, thresholds, weights, gates and the claim checker are unchanged from main.
- One validation at a time. The harness (`eval/dev/baseline.py`) now continues past a
  `scorer_error` row when at least one model answered (it stopped on the first failure before).

**Result: 20 of 26 ideas ok, 6 error rows**: D009, D014, D015, D024, D026 `scorer_error`
(a scorer call got no answer from any model in the chain) and D006 `other_model` (a fallback
model answered a pinned run). Error rows are not counted as verdicts.

On the 20 ok ideas (120 dimensions):
- **12 dimensions scored (10%).** By dimension: demand_pain 3, competition 0, differentiation 0,
  feasibility 1, risk 4, learning 4. Ideas with 0, 1, 2 scored dimensions: 11, 6, 3; none has 4.
- Why the rest have no score: **claim removed 94**, model said no evidence 13, invalid evidence id 1.
  Removed by rule: quote does not support 50, competitor not in knowledge base 34, name not in
  cited evidence 10 (106 claims checked).
- Verdicts: INSUFFICIENT_EVIDENCE 10, NO-GO 10; no GO or PIVOT. Both huge ideas that ran (D023,
  D025) are NO-GO.
- 127 s and 21k tokens per idea on average; models that answered: hosted-kaggle 116 calls,
  gemini-flash 2, qwen 1, zai 1.

**Reading.** With a capable model the scores are produced; the claim checker removes most of them
(94 of 106 checked). Missing evidence explains 13 dimensions. This does not meet the team target (4
of 6 dimensions on 60% of ideas) and does not fix the claim rule: that needs Bilal's decision
(#279, comment of 2026-12-04). Not verified here: whether the removed scores were right or wrong
(30 survivors and 15 removed claims have not been read by hand), and the result of the same set on
the Groq 120b model.

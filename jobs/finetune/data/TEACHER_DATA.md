# Fine-tune teacher data (AI labels, provisional)

`teacher_labels.jsonl.gz` is the output of the Kaggle teacher run (Qwen/Qwen2.5-7B-Instruct, 2026-11-29), one JSON object per line:
`tag` (`train`, `eval` or `labelled`), `idea`, `dim` (the dimension), `system` and `user` (the exact scorer prompt with its evidence), `ids`
(the evidence ids offered) and `teacher` (the model's JSON answer, or null when it did not parse). 1,584 rows. The scores are an AI's, not a
person's; they are labelled provisional everywhere (see `jobs/finetune/runs/AI_CHECK_2026-11-30.md` for how far they can be trusted).

| tag | rows | with a parsed teacher answer |
|---|---|---|
| train | 960 | 946 (the training set) |
| eval | 180 | 177 (held out, split by idea) |
| labelled | 444 | 430 (the 74 hand-labelled ideas, never trained on) |

The evidence is public card text from the committed snapshot; no e-mail addresses or keys (checked). The trained adapter is not in git
(74 MB); its results are in `jobs/finetune/runs/kaggle-2026-11-29.json`.
sha256 of the .gz: 3c4c55aab3564e8745301272fc58e24b216ba0cf605a6a4e3ddc3f1cde59377e

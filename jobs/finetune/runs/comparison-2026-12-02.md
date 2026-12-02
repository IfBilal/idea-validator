> **These 60 rows are training rows of the fine-tuned model.** Each has the same prompt as a `train` row in `jobs/finetune/data/teacher_labels.jsonl.gz` (all 44 ideas among them were trained on), and 36 of the 60 labels are still its training targets. The fine-tuned figures below therefore measure fit to data it saw, not generalisation, and cannot be compared fairly with base or hosted; the split-by-idea rule is not met for this table.

| Model | MAE vs human (95% CI) | Within 1 point | Valid JSON | Real evidence ids | Latency p50/p95 (s) | Cost / score (USD) |
|---|---|---|---|---|---|---|
| base | 2.10 [1.61, 2.60] | 0.48 | 0.85 | 0.91 | 22.81/39.83 | 0.00000 |
| finetuned | 1.37 [1.04, 1.72] | 0.54 | 1.00 | 1.00 | 14.99/33.18 | 0.00000 |
| hosted | 1.19 [0.84, 1.64] | 0.73 | 1.00 | 0.86 | 1.24/35.20 | 0.00000 |

MAE columns: lower is better. n = 60 hand-checked examples.

Per-dimension MAE:

| Dimension | base | finetuned | hosted |
|---|---|---|---|
| competition | 1.80 | 0.80 | 1.25 |
| demand_pain | 3.57 | 1.57 | 0.83 |
| differentiation | 3.00 | 1.56 | 1.25 |
| feasibility | 0.75 | 0.65 | 0.93 |
| learning | 1.38 | 1.05 | 0.69 |
| risk | 2.75 | 3.00 | 3.00 |

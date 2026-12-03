| Model | MAE vs human (95% CI) | Within 1 point | Valid JSON | Real evidence ids | Latency p50/p95 (s) | Cost / score (USD) |
|---|---|---|---|---|---|---|
| base | 1.44 [1.11, 1.81] | 0.57 | 0.92 | 0.92 | 11.87/16.44 | 0.00000 |
| finetuned | 0.55 [0.33, 0.79] | 0.85 | 1.00 | 1.00 | 9.85/14.14 | 0.00000 |
| hosted | 1.12 [0.89, 1.38] | 0.78 | 1.00 | 0.72 | 1.37/39.04 | 0.00000 |

MAE columns: lower is better. n = 60 hand-checked examples.

Per-dimension MAE:

| Dimension | base | finetuned | hosted |
|---|---|---|---|
| competition | 1.50 | 0.50 | 1.83 |
| demand_pain | 2.95 | 0.83 | 1.08 |
| differentiation | 1.29 | 1.00 | 1.60 |
| feasibility | 0.22 | 0.15 | 0.83 |
| learning | 0.83 | 0.55 | 0.40 |
| risk | 1.44 | 0.44 | 1.00 |

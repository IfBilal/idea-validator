# finetune (M10t): the scoring-model pipeline

Fine-tunes `Qwen/Qwen2.5-1.5B-Instruct` with QLoRA to score ONE idea on ONE dimension from retrieved evidence
(docs/harness/11, 09 §7). The model never outputs a verdict: only `score`, `confidence`, `evidence_ids`, `reason`.
Decisions and deviations: `docs/decisions/ADR-010-finetune-on-local-8gb-gpu.md`.

## Two environments
* **Root workspace (light, CI):** `uv sync --all-packages`. The pure-Python pieces and their tests (`jobs/finetune/tests`).
* **GPU venv (heavy):** `uv venv --python 3.12 ft-venv`, CUDA torch, then `jobs/finetune/requirements-gpu.txt`. Only
  `train`, `export` and the model runners need it.

## Pipeline (run from the repo root)
| Step | Command | Needs |
|---|---|---|
| Candidates (P8-T01) | `finetune.candidates.build_candidates` with the KB retriever | KB snapshot (#29/#30) |
| Draft labels (P8-T02) | `python -m finetune.draft_labels --candidates ... --out data/drafts.jsonl` | `GROQ_API_KEY` in `.env` |
| Human review (P8-T03) | `python -m finetune.review --reviewer taimoor` (and `bilal`) | **a person at a terminal** |
| Dataset (P8-T04) | `python -m finetune.dataset` | >= 60 hand-checked examples |
| Train (P8-T05) | `python -m finetune.train --run-id scorer-lora-v1` | GPU venv |
| Export (P8-T06) | `python -m finetune.export --run scorer-lora-v1 --llama-src ... --quantize-bin ...` | GPU venv, llama.cpp |
| Serve benchmark | `python -m finetune.bench --gguf ... --server llama-server --prompts data/val.jsonl` | llama.cpp CPU build |
| Compare (P8-T08) | `finetune.compare.compare_models` on `data/test.jsonl` | hand-checked test set (it must not contain training ideas: the first 60 checked rows do, see runs/comparison-2026-12-02.json) |

## Rules the code enforces (each has a test)
* Targets cite only evidence ids present in their own prompt; no evidence means abstain; no verdict wording or extra keys.
* Split by idea; zero overlap with `eval/labelled` by id and by text similarity >= 0.9, asserted on every build.
* Only `finetune.review` (human, TTY) creates `hand_checked`; the dataset build fails if fewer than 60 are reviewed.
* The comparison refuses synthetic or unchecked rows and gives every model the same prompt and token budget.
* Synthetic data (`finetune.synthetic`) is marked `synthetic: true`, git-ignored and refused by the dataset builder.
* No weights, no secrets in git (`*.gguf`, `*.safetensors`, `.env` are ignored).

## Teacher data (published)

The AI-labelled rows behind the Kaggle run (1,584 rows: 946 train and 177 held-out with a parsed teacher answer, 430 on the
labelled ideas) are in [`data/teacher_labels.jsonl.gz`](data/teacher_labels.jsonl.gz); [`data/TEACHER_DATA.md`](data/TEACHER_DATA.md)
describes the fields and counts. The labels are an AI's and provisional. The adapter (74 MB) is not in git; its results are in
`runs/kaggle-2026-11-29.json`.

## Real model, exported and served (2026-12-02)

The Kaggle adapter was merged on the CPU, converted and quantised to Q4_K_M with `python -m finetune.export --lean` (llama.cpp `08dc1ce`):
935 MiB, sha256 `b2ee8ee49b4404bff2d723bbbf324a56e0edd4a6fea4b7cc3436c0b06d00fa31`. The weights are not in git; they are attached to the
[release `scorer-lora-v1-provisional`](https://github.com/IfBilal/idea-validator/releases/tag/scorer-lora-v1-provisional). The benchmark and the
`/score` demonstration (local answer and hosted fallback) are in [`runs/real_serving.json`](runs/real_serving.json). On a 12-core CPU a score takes about 26 s
(p50) with real prompts, so hosted stays the default scorer. To serve it: `scripts/load_local_model.sh scorer-lora-v1.gguf`, restart `llm-local-0`, then set
`LOCAL_LLM_URL=http://llm-local:8080` and `LOCAL_MODEL_NAME=scorer-lora@v1` on the scorer.

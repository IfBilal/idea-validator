# GPU laptop runbook (RTX 4050, 6 GB VRAM, 16 GB RAM)

Written 2026-11-29. **Nothing in this file has been run on that laptop.** Every command is marked
"known" (run elsewhere, works) or "untested" (written from the code and docs, check it). Follow
`docs/TUNING_RUNBOOK.md` for what the numbers must be saved as; this file is only about using the
GPU so the work does not take 6 days on the free LLM tier.

## What the GPU is for, in order of value
1. **The tuning run (P10)**: 74 labelled ideas need 74 real verdicts. On the hosted free tier that is
   about 1.1M tokens, about 12 verdicts a day, about 6 days. A local model has no daily cap.
2. **The fine-tune (P8)**: QLoRA of `Qwen/Qwen2.5-1.5B-Instruct` fits in 6 GB (ADR-010 was written for
   an 8 GB card; use batch size 1, gradient accumulation 8, max length 1536, gradient checkpointing).
3. **Screenshot 22** (fine-tune comparison) and the REPORT comparison table.

## 0. Prerequisites (known)
- Linux or WSL2 with an NVIDIA driver (`nvidia-smi` works), Docker, `uv`, `git`, Python 3.12.
- Clone `IfBilal/idea-validator`, `uv sync --all-packages`.
- Do **not** put any key in git. `.env` only.

## 1. Serve a local model with llama.cpp (untested on this card)
6 GB VRAM budget: a 7B Q4_K_M model is about 4.7 GB plus KV cache, so it only fits with a small context
(`-c 3072`) and nothing else on the GPU. The safe choice is a 3B model.
```
# build llama.cpp with CUDA (one time)
git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
cmake -B build -DGGML_CUDA=ON && cmake --build build -j --target llama-server llama-quantize
# safe: Qwen2.5-3B-Instruct Q4_K_M (about 2 GB). Better quality, tight on 6 GB: Qwen2.5-7B-Instruct Q4_K_M.
./build/bin/llama-server -m <model>.gguf --host 127.0.0.1 --port 8080 -ngl 99 -c 4096 --parallel 1 --jinja
curl http://127.0.0.1:8080/v1/models      # OpenAI-compatible
```
Check the scorer prompt fits: the longest scorer prompt is about 3,000 tokens (evidence blocks).

## 2. The tuning run with the local model (untested; the design decision matters)
The production scorer calls a hosted model through M5. A run scored by a local model is a different
scorer, so state it: the "before" numbers are for the **local-first scorer configuration** (the scorer
already has this mode: `LOCAL_LLM_URL` set, see `services/scorer/src/svc_scorer/config.py`). If the thresholds
are then tuned on it, write an ADR saying so and do not claim they were tuned on the hosted model.

Two ways to run it. Pick the first unless the cluster is already up on this laptop.

**A. No cluster (recommended, simplest, untested):** call the scorer and verdict engine in process.
`jobs/evaluation` already has the runner (`python -m evaluation.run`); it drives the gateway API. The
smallest path is `docker compose` for postgres/redis/qdrant (`make up`), `make seed`, then run the services
natively (`uv run uvicorn svc_gateway.main:app` and so on, ports in each service README) with
`LOCAL_LLM_URL=http://127.0.0.1:8080` for the scorer and **no** Groq key. This path was not exercised end to
end; if it takes more than an hour to wire, use B.

**B. The kind cluster on that laptop (known to work on the first laptop, GPU wiring untested):**
`make k8s-up && make images && make deploy && make seed` (needs about 25 GB of disk). The in-cluster
`llm-local` Deployment is CPU llama.cpp and too slow. To use the GPU, run `llama-server` on the host and point
the scorer at it: add a Service plus Endpoints named `llm-local` that points at the docker bridge address of the
host (`docker network inspect kind` shows the gateway, usually 172.18.0.1) port 8080, scale the in-cluster
Deployment to 0, and add a NetworkPolicy egress rule scorer -> that IP:8080. Keep these as a separate
overlay (`k8s/overlays/gpu-host/`) so `gen_k8s.py` output and its drift test are untouched.

Then (known, from `docs/TUNING_RUNBOOK.md` Option B, but with no `--limit` because there is no daily cap):
```
export EVAL_USER=... EVAL_PASSWORD=...
uv run python -m evaluation.run --base-url http://127.0.0.1/api --out eval/results --resume \
    --max-total-cost-usd 5
make tune
```
Expect each verdict to take 2 to 6 minutes on a 4050 with a 3B model (the scorer makes about 6 calls), so the
74 items take roughly 3 to 7 hours. `--resume` makes a crash cheap.

## 3. Fine-tune on the 6 GB card (untested; the pipeline is known to run on CPU and Kaggle)
- The teacher data already exists: 1,584 teacher rows from a 7B teacher (Kaggle run), file
  `teacher_labels.jsonl` (about 7 MB). It is in the handover folder, **not** in git (AI-teacher labels,
  provisional). Student is `Qwen/Qwen2.5-1.5B-Instruct`.
- `/tmp/kk/ft/kaggle_finetune.py` (copy in the handover folder) trains the student from `teacher_labels.jsonl`
  when it sits next to the bundle (`RESUME` path). To run it locally: install CUDA torch, then
  `pip install "transformers>=4.56,<5" "peft>=0.17" "accelerate>=1.10" rank_bm25 pydantic pyyaml httpx
  opentelemetry-api sentencepiece`, **`pip uninstall -y torchao`** (the version clash that crashed the first
  Kaggle run), set `OUT=./out`, and point `BUNDLE` at a folder with `rubrics/ prompts/ libs/ jobs/ services/
  data/ candidates.jsonl teacher_labels.jsonl`. Reduce `per_device_train_batch_size` to 1, raise
  `gradient_accumulation_steps` to 8, set `max_length` 1536, fp16.
- Export and benchmark: `jobs/finetune/README.md` (`finetune.export`, `finetune.bench`, `finetune.compare`).
- The fine-tune labels come from an AI teacher, so every number is "provisional" and must say so in the report.

## 4. Things that will bite
- 16 GB RAM: do not run the kind cluster, a 7B model and training at the same time. Stop the cluster before training.
- Windows/WSL2: CUDA in WSL2 works; keep the repo in the Linux filesystem, not `/mnt/c`.
- The Groq key is not needed for any of this. Do not paste keys into chat or commit them.
- Disk: kind images about 10 GB, HF models about 3 to 15 GB. The first laptop hit 95% disk.

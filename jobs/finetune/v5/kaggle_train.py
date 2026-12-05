"""LoRA fine-tune of Qwen2.5-1.5B-Instruct on the scorer@v5 task (verbatim facts and an assessment).

Self-contained for a Kaggle GPU kernel. Loss on assistant tokens only. Writes /kaggle/working/adapter
and /kaggle/working/run.json.
"""
import json, os, time, glob, subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)  # peft refuses the kernel image's old torchao (run of 2026-12-03)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "peft>=0.17", "accelerate>=1.10", "transformers>=4.56,<5"], check=False)
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup
from peft import LoraConfig, get_peft_model

BASE = "Qwen/Qwen2.5-1.5B-Instruct"
MAX_LEN = 4608  # a scorer@v5 prompt is about 3.5k tokens, the answer about 300
EPOCHS = 2
LR = 2e-4
data_dir = os.path.dirname(glob.glob("/kaggle/input/**/train.jsonl", recursive=True)[0])
tok = AutoTokenizer.from_pretrained(BASE)
model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32, device_map="auto")
model.gradient_checkpointing_enable()
model.enable_input_require_grads()
model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
    target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"]))
for p in model.parameters():
    if p.requires_grad: p.data = p.data.float()  # fp32 LoRA weights, fp16 base

def enc(msgs):
    prompt = tok.apply_chat_template(msgs[:2], add_generation_prompt=True, tokenize=True)
    full = tok.apply_chat_template(msgs, tokenize=True)
    prompt = list(prompt["input_ids"] if hasattr(prompt, "keys") else prompt)
    full = list(full["input_ids"] if hasattr(full, "keys") else full)
    ids = full[:MAX_LEN]
    labels = ([-100] * len(prompt) + full[len(prompt):])[:MAX_LEN]
    return ids, labels

def load(name):
    rows = [json.loads(l) for l in open(f"{data_dir}/{name}.jsonl")]
    out = [enc(r["messages"]) for r in rows]
    return [(i, l) for i, l in out if any(x != -100 for x in l)]

train, val = load("train"), load("val")
print("train", len(train), "val", len(val), flush=True)
dev = next(model.parameters()).device
opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=LR, weight_decay=0.0)
BATCH, ACCUM = 1, 8
steps = EPOCHS * len(train) // (BATCH * ACCUM)
sched = get_cosine_schedule_with_warmup(opt, int(0.05 * steps), steps)
model.train(); t0 = time.time(); log = []; step = 0
import random
random.seed(7)
for ep in range(EPOCHS):
    random.shuffle(train)
    run = 0.0
    for k, (ids, labels) in enumerate(train, 1):
        x = torch.tensor([ids], device=dev); y = torch.tensor([labels], device=dev)
        loss = model(input_ids=x, labels=y).loss / ACCUM
        loss.backward(); run += loss.item()
        if k % ACCUM == 0:
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad(); step += 1
            if step % 10 == 0:
                log.append({"step": step, "loss": round(run / 10 * 1.0, 4), "t": round(time.time() - t0)}); run = 0.0
                print(log[-1], flush=True)
model.eval(); vloss = 0.0
with torch.no_grad():
    for ids, labels in val[:100]:
        vloss += model(input_ids=torch.tensor([ids], device=dev), labels=torch.tensor([labels], device=dev)).loss.item()
model.save_pretrained("/kaggle/working/adapter")
json.dump({"base": BASE, "epochs": EPOCHS, "train_rows": len(train), "val_loss_100": round(vloss / min(100, len(val)), 4), "seconds": round(time.time() - t0), "log": log, "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}, open("/kaggle/working/run.json", "w"))
print("done", time.time() - t0)

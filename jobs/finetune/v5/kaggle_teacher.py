"""Kaggle GPU kernel: sample teacher answers for scorer@v5 prompts and judge their quotes.

Input dataset (attached as /kaggle/input/<any>/): prompts.jsonl (pid, system, user, evidence, dimension, idea)
and judge.json (the relevance@v2 system and user templates). Output: /kaggle/working/teacher_out.jsonl, one line
per prompt: {pid, cands: [{text, answer, judge}]} where judge is the batched relevance answer for that
candidate's quotes (or null). The model is a teacher: nothing here is a label until the local verifier passes it.
"""

import glob, html, json, os, re, subprocess, sys, time

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "vllm"], check=False)
from vllm import LLM, SamplingParams  # noqa: E402

MODEL = "Qwen/Qwen2.5-14B-Instruct-AWQ"
N_SAMPLES = 3
src = os.path.dirname(glob.glob("/kaggle/input/**/prompts.jsonl", recursive=True)[0])
rows = [json.loads(l) for l in open(f"{src}/prompts.jsonl")]
judge = json.load(open(f"{src}/judge.json"))
print("prompts", len(rows), flush=True)

llm = LLM(
    model=MODEL,
    quantization="awq",
    dtype="half",
    max_model_len=8192,
    gpu_memory_utilization=0.92,
    enforce_eager=True,
)


def chat(msgs_list, params):
    outs = llm.chat(msgs_list, params, use_tqdm=False)
    return [[c.text for c in o.outputs] for o in outs]


def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


t0 = time.time()
sample = SamplingParams(temperature=0.6, top_p=0.9, max_tokens=700, n=N_SAMPLES)
greedy = SamplingParams(temperature=0.0, max_tokens=700, n=1)
BATCH = 48
out = open("/kaggle/working/teacher_out.jsonl", "w")
for start in range(0, len(rows), BATCH):
    chunk = rows[start : start + BATCH]
    msgs = [
        [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]}]
        for r in chunk
    ]
    sampled = chat(msgs, sample)
    greedy_txt = chat(msgs, greedy)
    cands = []
    for r, many, g in zip(chunk, sampled, greedy_txt):
        texts = [g[0]] + list(many)
        cands.append([{"text": t, "answer": parse(t), "judge": None} for t in texts])
    # judge every candidate that cites quotes (one batched call per candidate, like the critic)
    jobs, where = [], []
    for ci, (r, cs) in enumerate(zip(chunk, cands)):
        for k, c in enumerate(cs):
            a = c["answer"]
            facts = (a or {}).get("facts") if isinstance(a, dict) else None
            if not isinstance(facts, list) or not facts:
                continue
            facts = [f for f in facts if isinstance(f, dict) and isinstance(f.get("quote"), str)][
                :3
            ]
            if not facts:
                continue
            blocks = "\n".join(
                '<passage n="%d" card="%s">%s</passage>'
                % (
                    n,
                    html.escape(
                        (r["evidence"].get(f.get("evidence_id"), {}).get("name") or ""), quote=True
                    )[:120],
                    html.escape(f["quote"][:400], quote=False),
                )
                for n, f in enumerate(facts, 1)
            )
            user = (
                judge["user"]
                .replace("{idea_text}", html.escape(" ".join(r["idea"].split()), quote=False))
                .replace("{dimension}", r["dimension"])
                .replace("{passage_blocks}", blocks)
                + judge["hint"]
            )
            jobs.append(
                [{"role": "system", "content": judge["system"]}, {"role": "user", "content": user}]
            )
            where.append((ci, k, len(facts)))
    if jobs:
        for (ci, k, nf), txt in zip(where, chat(jobs, greedy)):
            j = parse(txt[0])
            rel = j.get("relevant") if isinstance(j, dict) else None
            if isinstance(rel, list) and len(rel) == nf and all(isinstance(x, bool) for x in rel):
                cands[ci][k]["judge"] = rel
    for r, cs in zip(chunk, cands):
        out.write(json.dumps({"pid": r["pid"], "cands": cs}) + "\n")
    out.flush()
    print("done", start + len(chunk), "of", len(rows), round(time.time() - t0), "s", flush=True)
out.close()
print("finished", round(time.time() - t0), "s", flush=True)

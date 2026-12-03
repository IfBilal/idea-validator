# ruff: noqa: E501
"""Run the base / fine-tuned / hosted comparison (P8-T08) on the hand-checked test rows.

    uv run python jobs/finetune/run_comparison.py --test data/test.jsonl \
        --base-url http://127.0.0.1:8091 --tuned-url http://127.0.0.1:8092 --out jobs/finetune/runs/comparison

The two local models are llama-server processes (Q4_K_M GGUFs, JSON-schema constrained decoding, as deployed).
The hosted model is called through M5 from inside the scorer pod (``kubectl exec``), one fresh run id per row.
"""

import argparse
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from finetune.compare import (
    Generation,
    LlamaServerModel,
    compare_models,
    failure_case,
    render_markdown,
    write_outputs,
)
from finetune.schema import SCORE_JSON_SCHEMA

HOSTED_CALL = r"""
import json, os, sys, time, urllib.request
req = json.load(sys.stdin)
body = {"run_id": req["run_id"], "agent": "scorer", "model": req["model"],
        "messages": [{"role": "system", "content": req["system"]}, {"role": "user", "content": req["user"]}],
        "max_tokens": req["max_tokens"], "temperature": 0, "response_format": "json"}
r = urllib.request.Request("http://tools:8000/llm/v1/chat/completions", method="POST",
    headers={"X-Internal-Token": os.environ["INTERNAL_TOKEN"], "Content-Type": "application/json"},
    data=json.dumps(body).encode())
t = time.perf_counter()
try:
    d = json.loads(urllib.request.urlopen(r, timeout=120).read())
    text = d["choices"][0]["message"]["content"]
    err = ""
except Exception as exc:  # reported, never hidden
    text, err = "", type(exc).__name__ + ": " + str(exc)[:120]
print(json.dumps({"text": text, "seconds": time.perf_counter() - t, "error": err}))
"""


class HostedViaScorerPod:
    """Hosted model through M5, called from inside the scorer pod. Failures are counted, not retried away."""

    def __init__(self, *, model: str, pause_s: float = 2.0) -> None:
        self.model = model
        self._n = 0
        self._pause = pause_s
        self.errors: list[str] = []

    def generate(self, *, system: str, user: str, max_tokens: int) -> Generation:
        self._n += 1
        payload = json.dumps(
            {
                "run_id": f"run_cmp{self._n:05d}",
                "model": self.model,
                "system": system,
                "user": user,
                "max_tokens": max_tokens,
            }
        )
        cmd = ["kubectl", "-n", "idea-validator", "exec", "-i", "deploy/scorer", "--"]
        cmd += ["python", "-c", HOSTED_CALL]
        done = subprocess.run(  # noqa: S603
            cmd, input=payload, capture_output=True, text=True, timeout=240, check=False
        )
        try:
            out = json.loads(done.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            out = {
                "text": "",
                "seconds": 0.0,
                "error": f"kubectl exec failed: {done.stderr[-120:]}",
            }
        if out["error"]:
            self.errors.append(f"row {self._n}: {out['error']}")
        time.sleep(self._pause)
        return Generation(text=out["text"], seconds=out["seconds"])


class Recording:
    """Wrap a model and keep every raw output, so the numbers can be re-derived and audited."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.outputs: list[str] = []

    def generate(self, *, system: str, user: str, max_tokens: int) -> Generation:
        gen: Generation = self._inner.generate(system=system, user=user, max_tokens=max_tokens)
        self.outputs.append(gen.text)
        return gen


def _score_of(text: str) -> tuple[bool, float | None]:
    """(valid JSON object with a score key, the score or None for an abstention)."""
    try:
        body = json.loads(text)
    except ValueError:
        return False, None
    if not isinstance(body, dict) or "score" not in body:
        return False, None
    value = body["score"]
    return True, None if value is None else float(value)


def split_by_label(rows: list[dict[str, Any]], outputs: list[str]) -> dict[str, Any]:
    """Half of the hand-checked labels are abstentions, which the plain MAE cannot score.

    So: on the rows with a number, the mean error and the share within one point (a model abstention
    there counts as a miss); on all rows, whether the model abstains exactly where the label does.
    """
    num_err: list[float] = []
    missed = 0
    agree = 0
    label_abstain = 0
    model_abstain_on_number = 0
    for row, text in zip(rows, outputs, strict=True):
        label = row["meta"]["final_label"]
        valid, score = _score_of(text)
        if label is None:
            label_abstain += 1
        agree += int(valid and (score is None) == (label is None))
        if label is not None:
            if valid and score is not None:
                num_err.append(abs(score - float(label)))
            else:
                missed += 1
                model_abstain_on_number += int(valid)
    n_num = len(rows) - label_abstain
    return {
        "rows_with_number": n_num,
        "rows_with_abstain_label": label_abstain,
        "mae_on_numbers": sum(num_err) / len(num_err) if num_err else None,
        "within_1_on_numbers": (sum(1 for e in num_err if e <= 1) / n_num) if n_num else None,
        "no_number_given_where_label_has_one": missed,
        "abstain_agreement_all_rows": agree / len(rows) if rows else None,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--test", required=True)
    p.add_argument("--base-url", required=True)
    p.add_argument("--tuned-url", required=True)
    p.add_argument("--out", required=True, help="path without extension")
    p.add_argument("--hosted-model", default="hosted-cheap", help="M5 alias, see config/llm.yaml")
    p.add_argument("--only", default="", help="comma list of base,finetuned,hosted")
    a = p.parse_args()
    rows: list[dict[str, Any]] = [
        json.loads(x) for x in Path(a.test).read_text().splitlines() if x.strip()
    ]
    hosted = HostedViaScorerPod(model=a.hosted_model)
    models: dict[str, Any] = {
        "base": Recording(LlamaServerModel(a.base_url, schema=SCORE_JSON_SCHEMA)),
        "finetuned": Recording(LlamaServerModel(a.tuned_url, schema=SCORE_JSON_SCHEMA)),
        "hosted": Recording(hosted),
    }
    if a.only:
        models = {k: v for k, v in models.items() if k in a.only.split(",")}
    result = compare_models(rows, models)
    result["hosted_model"] = a.hosted_model
    result["hosted_errors"] = hosted.errors
    for name, model in models.items():
        result["models"][name]["by_label_kind"] = split_by_label(rows, model.outputs)
    result["raw_outputs"] = {name: model.outputs for name, model in models.items()}
    result["failure_case"] = failure_case(result, train_counts={})
    out = Path(a.out)
    write_outputs(result, out.with_suffix(".json"), out.with_suffix(".md"))
    print(render_markdown(result))


if __name__ == "__main__":
    main()

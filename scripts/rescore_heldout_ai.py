"""Rescore the saved held-out model outputs against two label sets. No model calls.

Usage: uv run python scripts/rescore_heldout_ai.py

Rows are the lines of jobs/finetune/data/drafts_heldout.jsonl, in the order of the saved raw outputs.
An abstaining label counts as 0 (as finetune.compare does). Two conventions for the model side:

  numbers   only rows where the model returned a parsable numeric score (finetune.metrics.score_outputs,
            the convention of the tables in the report);
  all rows  all 60; a model abstention or an unparsable reply also counts as 0.
"""

import json
from pathlib import Path

from finetune.metrics import _parse, score_outputs

DATA = Path("jobs/finetune/data")
RAW = Path("jobs/finetune/runs/comparison-heldout-2026-12-03.json")


def main() -> None:
    drafts = [json.loads(x) for x in (DATA / "drafts_heldout.jsonl").read_text().splitlines()]
    ai = {
        (r["idea_id"], r["dimension"]): r["final_label"]
        for f in sorted((DATA / "ai_reviews_heldout").glob("*.jsonl"))
        for r in map(json.loads, f.read_text().splitlines())
    }
    keys = [(d["meta"]["idea_id"], d["meta"]["dimension"]) for d in drafts]
    label_sets = {
        "teacher drafts": [json.loads(d["messages"][2]["content"])["score"] for d in drafts],
        "second AI review": [ai[k] for k in keys],
    }
    raw = json.loads(RAW.read_text())["raw_outputs"]
    for title, labels in label_sets.items():
        print(f"== {title}: {sum(v is None for v in labels)} abstaining labels")
        human = [0.0 if v is None else float(v) for v in labels]
        for model in ("base", "finetuned", "hosted"):
            items = [
                {"dimension": k[1], "human": h, "provided": [], "output": o}
                for k, h, o in zip(keys, human, raw[model], strict=True)
            ]
            m = score_outputs(items)
            parsed = [_parse(o) for o in raw[model]]
            n = sum(1 for p in parsed if p and p["score"] is not None)
            every = [
                abs((float(p["score"]) if p and p["score"] is not None else 0.0) - h)
                for p, h in zip(parsed, human, strict=True)
            ]
            lo, hi = m["mae_ci95"]
            print(
                f"{model:10s} numbers: MAE {m['mae']:.2f} [{lo:.2f}, {hi:.2f}] (n={n})"
                f" | all rows: MAE {sum(every) / len(every):.2f}"
            )


if __name__ == "__main__":
    main()

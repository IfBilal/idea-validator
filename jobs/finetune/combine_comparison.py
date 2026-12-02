"""Merge two run_comparison.py outputs (the local arms, then the hosted arm).

uv run python jobs/finetune/combine_comparison.py A.json B.json \
        --out jobs/finetune/runs/comparison-DATE
"""

import argparse
import json
from pathlib import Path
from typing import Any

from finetune.compare import failure_case, render_markdown, write_outputs


def combine(parts: list[dict[str, Any]]) -> dict[str, Any]:
    first = parts[0]
    out: dict[str, Any] = {
        "n_test": first["n_test"],
        "max_tokens": first["max_tokens"],
        "models": {},
    }
    out["raw_outputs"] = {}
    for part in parts:
        if part["n_test"] != out["n_test"]:
            raise ValueError("the parts were run on different test sets")
        for name, metrics in part["models"].items():
            if name in out["models"]:
                raise ValueError(f"model {name} appears in two parts")
            out["models"][name] = metrics
        out["raw_outputs"].update(part.get("raw_outputs", {}))
        for key in ("hosted_model", "hosted_errors"):
            if (
                key in part
                and part["models"].get("hosted") is not None
                and "hosted" in part["models"]
            ):
                out[key] = part[key]
    out["failure_case"] = failure_case(out, train_counts={})
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("parts", nargs="+", help="file.json or file.json:model,model")
    p.add_argument("--out", required=True, help="path without extension")
    a = p.parse_args()
    parts = []
    for spec in a.parts:  # "file.json" or "file.json:base,finetuned" to take only some models
        path, _, keep = spec.partition(":")
        part = json.loads(Path(path).read_text())
        if keep:
            names = keep.split(",")
            part["models"] = {k: v for k, v in part["models"].items() if k in names}
            part["raw_outputs"] = {
                k: v for k, v in part.get("raw_outputs", {}).items() if k in names
            }
        parts.append(part)
    result = combine(parts)
    out = Path(a.out)
    write_outputs(result, out.with_suffix(".json"), out.with_suffix(".md"))
    print(render_markdown(result))


if __name__ == "__main__":
    main()

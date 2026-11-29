"""Tuning cases from a teacher-scored pass (a PROXY run, no cluster, no LLM tokens).

The Kaggle fine-tune job scores every labelled idea on all six dimensions with a 7B teacher model
(``teacher_labels.jsonl``, rows tagged ``labelled``, six per idea in candidate order). This turns those
scores into ``TuningCase`` lines so ``make tune`` can run the pure M11 engine over them.

It is NOT the full-system run (docs/TUNING_RUNBOOK.md): evidence comes from a BM25 stand-in for the KB,
the scorer is Qwen2.5-7B-Instruct, not the hosted model, and the gate inputs are rebuilt from the rows.
Cases are written with ``human_reviewed: true`` only because the verdict labels are Bilal's human labels;
the SCORES are an AI teacher's. Every number from this must be called a proxy.

usage: python scripts/proxy_tuning_cases.py <teacher_labels.jsonl> <out.cases.jsonl> [counts.json]

counts.json maps an item id to [n_sources, n_platforms] of the REAL hybrid+rerank retrieval over the
snapshot (top 10 cards), the gate inputs the production evidence step would see. Without it the
counts come from the cards the teacher cited (too few: most ideas then read INSUFFICIENT_EVIDENCE).
"""

import gzip
import json
import sys
from pathlib import Path

from svc_verdict.models.inputs import EngineInput
from svc_verdict.services.engine import run_core
from svc_verdict.services.engine_config import load_engine_config

from common.schemas.types import DIMENSIONS

ROOT = Path(__file__).resolve().parents[1]


def main(teacher_path: Path, out: Path, counts_path: Path | None = None) -> int:
    counts = json.loads(counts_path.read_text()) if counts_path else {}
    rows = [json.loads(x) for x in teacher_path.read_text().splitlines() if x.strip()]
    lab = [r for r in rows if r["tag"] == "labelled"]
    candidates = [
        json.loads(x) for x in (ROOT / "eval/labelled/candidates.jsonl").read_text().splitlines()
    ]
    final = {
        d["id"]: d
        for d in map(
            json.loads, (ROOT / "eval/labelled/labelled_set.jsonl").read_text().splitlines()
        )
    }
    assert len(lab) == len(DIMENSIONS) * len(candidates), (len(lab), len(candidates))
    platform_of = {}
    snapshot = ROOT / "data/snapshots/cards-20261127.jsonl.gz"
    with gzip.open(snapshot, "rt") as fh:
        for line in fh:
            card = json.loads(line)
            platform_of[card["id"]] = card["source"]
    cfg = load_engine_config(ROOT / "config")
    written = skipped = 0
    lines = []
    for i, cand in enumerate(candidates):
        block = lab[i * len(DIMENSIONS) : (i + 1) * len(DIMENSIONS)]
        assert all(r["idea"] == cand["idea_text"] for r in block), cand["id"]
        by_dim = {r["dim"]: r for r in block}
        scores, cards = [], set()
        for dim in DIMENSIONS:
            t = by_dim[dim]["teacher"]
            if t is None or t["score"] is None:
                scores.append(
                    {"dimension": dim, "score": None, "confidence": 0.0, "evidence_ids": []}
                )
                continue
            ids = list(t["evidence_ids"])
            cards |= {e.split("#")[0] for e in ids}
            scores.append(
                {
                    "dimension": dim,
                    "score": t["score"],
                    "confidence": t["confidence"],
                    "evidence_ids": ids,
                }
            )
        profile = cand["profile"]
        available = profile["hours_per_week"] * profile["weeks_available"] * profile["team_size"]
        item = final[cand["id"]]
        payload = {
            "profile": {
                k: profile[k] for k in ("goal", "hours_per_week", "weeks_available", "team_size")
            },
            "scores": scores,
            "gate_inputs": {
                "n_sources": counts.get(cand["id"], [len(cards)])[0],
                "n_platforms": counts[cand["id"]][1]
                if cand["id"] in counts
                else len({platform_of[c] for c in cards if c in platform_of}),
                "estimated_effort_hours": item.get("estimated_effort_hours") or available / 2,
                "risk_blocker": None,
                "duplicate_of": None,
            },
        }
        try:
            run_core(EngineInput.model_validate({"idea_id": cand["id"], **payload}), cfg)
        except Exception:
            skipped += 1
            continue
        lines.append(
            json.dumps(
                {
                    "id": cand["id"],
                    "input": payload,
                    "human_verdict": item["human_verdict"],
                    "human_reviewed": True,
                }
            )
        )
        written += 1
    out.write_text("\n".join(lines) + "\n")
    print(f"wrote {written} cases, skipped {skipped}: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(
        main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
    )

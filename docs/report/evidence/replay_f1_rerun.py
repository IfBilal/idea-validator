"""Replay the 61 valid rerun cases through the engine before (min 6 scored = m11@v1) and after (m11@v2).

No model call. Input: eval/results/rerun/20261203T121552Z.cases.jsonl (scores as the live system
produced them on the labelled set, before the fixes); labels are Bilal's human verdicts. 'Before'
is the v2 code with coverage.min_scored = 6, which reproduces v1 (any unscored dimension decides).
Run: uv run python docs/report/evidence/replay_f1_rerun.py
"""

import collections
import json
from pathlib import Path

import yaml

from svc_verdict.models.inputs import EngineInput
from svc_verdict.services.engine import run_core
from svc_verdict.services.engine_config import parse_engine_config

ROOT = Path(__file__).resolve().parents[3]
cfg = parse_engine_config(yaml.safe_load((ROOT / "config" / "verdict.yaml").read_text()))
before_cfg = cfg.model_copy(update={"coverage": cfg.coverage.model_copy(update={"min_scored": 6})})
cases = [
    json.loads(line)
    for line in (ROOT / "eval/results/rerun/20261203T121552Z.cases.jsonl").read_text().splitlines()
]
out = {"n": len(cases), "before": collections.Counter(), "after": collections.Counter(), "rows": []}
agree = {"before": 0, "after": 0}
false_go = {"before": 0, "after": 0}
for case in cases:
    inp = EngineInput.model_validate(case["input"])
    b, a = run_core(inp, before_cfg).verdict, run_core(inp, cfg).verdict
    human = case["human_verdict"]
    out["before"][b] += 1
    out["after"][a] += 1
    agree["before"] += b == human
    agree["after"] += a == human
    false_go["before"] += b == "GO" and human == "NO-GO"
    false_go["after"] += a == "GO" and human == "NO-GO"
    out["rows"].append({"id": case["id"], "human": human, "before": b, "after": a})
out["agreement"] = agree
out["false_go"] = false_go
out["before"], out["after"] = dict(out["before"]), dict(out["after"])
(Path(__file__).with_name("replay-f1-rerun-2026-12-04.json")).write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "rows"}))

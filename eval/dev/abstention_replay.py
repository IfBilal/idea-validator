"""Replay recorded cards under the current abstention rule and two proposed ones (finding F1).

Current rule (engine.py run_core step 3): any abstained dimension -> INSUFFICIENT_EVIDENCE.
Proposal A: no early abstention; weights renormalised over the scored dimensions; the existing
confidence rule decides (an abstained dimension counts as confidence 0 in the mean, so the PDF's own
confidence formula punishes the gap); floors apply to the scored dimensions only.
Proposal B: as A, and at least 4 of 6 dimensions must be scored.
No threshold, floor or weight value is changed or tuned. Input: a .cases.jsonl of a tuning run.
Usage: uv run python eval/dev/abstention_replay.py CASES.jsonl --out OUT.json
"""

import argparse
import collections
import json
from pathlib import Path

import yaml
from svc_verdict.models.inputs import EngineInput
from svc_verdict.services.engine import EPS, evaluate, overall_confidence, run_core
from svc_verdict.services.engine_config import parse_engine_config

DIMS = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
FLOOR_DIMS = DIMS[:5]


def proposed(inp: EngineInput, cfg, min_scored: int) -> str:  # type: ignore[no-untyped-def]
    core = run_core(inp, cfg)
    if core.verdict != "INSUFFICIENT_EVIDENCE" or core.gates["duplicate"] != "pass":
        return core.verdict  # a gate decided, or the current rule did not abstain
    scored = {d: v for d, v in core.adjusted_scores.items() if v is not None}
    if len(scored) < max(1, min_scored):
        return "INSUFFICIENT_EVIDENCE"
    weights = cfg.weights_for(inp.profile.goal)
    total_w = sum(weights[d] for d in scored)
    total = sum(weights[d] * scored[d] for d in scored) / total_w * 20  # 0..100
    confs = [core.adjusted_confidences[d] if d in scored else 0.0 for d in DIMS]
    conf = overall_confidence(confs, inp.gate_inputs.n_sources, cfg)
    if conf < cfg.confidence.min - EPS:
        return "INSUFFICIENT_EVIDENCE"
    th = cfg.thresholds
    floor_ok = all(scored[d] >= th.floor - EPS for d in FLOOR_DIMS if d in scored)
    if total >= th.T_go - EPS and floor_ok:
        return "GO"
    return "PIVOT" if total >= th.T_no - EPS else "NO-GO"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    cfg = parse_engine_config(yaml.safe_load(Path("config/verdict.yaml").read_text()))
    rows = [json.loads(line) for line in args.cases.read_text().splitlines() if line.strip()]
    out: dict[str, object] = {"n": len(rows)}
    for name, fn in (
        ("current", lambda i: evaluate(i, cfg).verdict),
        ("proposal_A", lambda i: proposed(i, cfg, 1)),
        ("proposal_B_min4", lambda i: proposed(i, cfg, 4)),
    ):
        verdicts, agree, false_go = collections.Counter(), 0, 0
        for r in rows:
            v = fn(EngineInput.model_validate(r["input"]))
            verdicts[v] += 1
            agree += v == r["human_verdict"].replace(
                "INSUFFICIENT EVIDENCE", "INSUFFICIENT_EVIDENCE"
            )
            false_go += v == "GO" and r["human_verdict"] == "NO-GO"
        out[name] = {"verdicts": dict(verdicts), "agreement": round(agree / len(rows), 3),
                     "false_go": false_go}  # fmt: skip
    args.out.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

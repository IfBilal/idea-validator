from pathlib import Path

import yaml
from svc_verdict.models.inputs import EngineInput
from svc_verdict.services.engine import evaluate
from svc_verdict.services.engine_config import parse_engine_config

cfg = parse_engine_config(yaml.safe_load(Path("config/verdict.yaml").read_text()))
D = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]


def mk(
    scores,
    conf=0.8,
    goal="portfolio",
    n=6,
    pl=3,
    eff=100,
    hpw=10,
    weeks=24,
    risk=None,
    dup=None,
    team=1,
):
    return EngineInput.model_validate(
        {
            "profile": {
                "goal": goal,
                "hours_per_week": hpw,
                "weeks_available": weeks,
                "team_size": team,
            },
            "scores": [
                {
                    "dimension": d,
                    "score": s,
                    "confidence": conf,
                    "evidence_ids": ["card_aaaaaaaa#c0"] if s is not None else [],
                }
                for d, s in zip(D, scores, strict=True)
            ],
            "gate_inputs": {
                "n_sources": n,
                "n_platforms": pl,
                "estimated_effort_hours": eff,
                "risk_blocker": risk,
                "duplicate_of": dup,
            },
        }
    )


def show(name, i):
    r = evaluate(i, cfg)
    gates = r.gates.model_dump() if hasattr(r.gates, "model_dump") else r.gates
    print(
        f"{name:42s} {r.verdict:22s} {r.stability:10s} score={r.score} conf={r.confidence} "
        f"weakest={r.weakest_dimension} gates={gates}"
    )
    return r


base = [3.5, 2.0, 3.0, 4.0, 3.5, 4.5]
r = show("PDF 5.4 worked example (70.5 GO?)", mk(base))
print("  sensitivity:", r.sensitivity.flips[:3] if r.sensitivity.flips else r.sensitivity.note)
show("what-if Competition 3.0 (73.5 stable?)", mk([3.5, 3.0, 3.0, 4.0, 3.5, 4.5]))
show("same input twice (determinism)", mk(base))
show("evidence gate: 2 sources", mk(base, n=2))
show("evidence gate: 1 platform", mk(base, pl=1))
show("feasibility gate: 300h vs 240h", mk(base, eff=300))
show("risk blocker", mk(base, risk="scrapes personal data"))
show("duplicate, diff 3.0 (passes)", mk(base, dup="Notion"))
show("duplicate, diff 2.0 (NO-GO)", mk([3.5, 2.0, 2.0, 4.0, 3.5, 4.5], dup="Notion"))
show("floor breach 1.0 demand", mk([1.0, 4, 4, 4, 4, 4]))
show("learning below floor (exempt)", mk([4, 4, 4, 4, 4, 0.5]))
show("low confidence 0.3", mk(base, conf=0.3, n=3))
show("all 5 scores GO high", mk([5, 5, 5, 5, 5, 5]))
show("score ~ 45 -> NO-GO", mk([2, 2, 2, 2, 2, 2]))
show("one abstained dimension", mk([None, 2.0, 3.0, 4.0, 3.5, 4.5]))
show("startup goal weights", mk(base, goal="startup"))
show("course_project solo 20h (NO-GO) ", mk(base, goal="course_project", eff=200, hpw=5, weeks=4))
show(
    "same idea, 200 free hours (passes gate)",
    mk(base, goal="course_project", eff=200, hpw=10, weeks=20),
)

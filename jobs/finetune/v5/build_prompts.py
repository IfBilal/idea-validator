"""Render the exact scorer@v5 prompts (system + user) for collected ideas, one per idea and dimension.

  uv run python jobs/finetune/v5/build_prompts.py collected.jsonl prompts.jsonl

Uses the scorer service's own PromptBuilder, so a training prompt is byte for byte what the live scorer
sends. A dimension with no evidence is skipped (the validators abstain on it without calling a model).
"""

import json
import sys
from pathlib import Path

import yaml

from common.schemas import DIMENSIONS, ScoreEvidence, ScoreRequest, StudentProfile
from svc_scorer.services.prompt import PROFILE_DIMENSIONS, PromptBuilder

ROOT = Path(__file__).resolve().parents[3]
VERSIONS = {  # the live pins (config/verdict.yaml rubrics)
    "demand_pain": "demand_pain@v1",
    "competition": "competition@v1",
    "differentiation": "differentiation@v1",
    "feasibility": "feasibility@v1",
    "risk": "risk@v1",
    "learning": "learning@v1",
}


def rubric_features(rubric_id: str) -> list[str]:
    data = yaml.safe_load((ROOT / "rubrics" / f"{rubric_id}.yaml").read_text())
    return list(data.get("features") or [])


def main(src: str, dst: str) -> None:
    builder = PromptBuilder(ROOT / "rubrics", ROOT / "prompts")
    n = 0
    with open(dst, "w") as out:
        for line in open(src):
            row = json.loads(line)
            evidence = [ScoreEvidence.model_validate(e) for e in row["evidence"]]
            for dim in DIMENSIONS:
                rid = VERSIONS[dim]
                feats = {
                    k: row["features"][k] for k in rubric_features(rid) if k in row["features"]
                }
                profile = (
                    StudentProfile.model_validate(row["profile"])
                    if dim in PROFILE_DIMENSIONS
                    else None
                )
                req = ScoreRequest(
                    rubric_id=rid,
                    idea=row["idea_text"],
                    profile=profile,
                    evidence=evidence,
                    features=feats,
                    run_id="run_v5data0001",
                )
                system, user = builder.build(req)
                out.write(
                    json.dumps(
                        {
                            "pid": f"{row['id']}:{dim}",
                            "idea_id": row["id"],
                            "split": row["split"],
                            "dimension": dim,
                            "idea": row["idea_text"],
                            "system": system,
                            "user": user,
                            "evidence": {
                                e.evidence_id: {
                                    "quote": e.quote,
                                    "name": e.card_name,
                                    "source": e.source,
                                }
                                for e in evidence
                            },
                        }
                    )
                    + "\n"
                )
                n += 1
    print("prompts", n)


main(sys.argv[1], sys.argv[2])

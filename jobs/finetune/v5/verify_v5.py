"""Turn teacher samples into verified training rows for the scorer@v5 task.

  uv run python jobs/finetune/v5/verify_v5.py prompts.jsonl teacher_out.jsonl out_dir [--max-rows N]

A sampled answer becomes a label only if it passes the critic's own checks (quotes are exact substrings of the
cited card, names and numbers are grounded, the relevance judge accepted every quote) and has the shape the live
scorer expects. Among the passing answers the one closest to the others' mean score is kept (consensus), so a
single odd sample does not become a label. An abstention is kept only when most samples abstain. Splits are by idea.
Scores are the teacher's: the labels are machine-verified, not human.
"""

import asyncio
import json
import re
import statistics
import sys
from pathlib import Path

from common.schemas import Claim, Fact
from svc_critic.models.evidence import EvidenceRecord
from svc_critic.services.structured import check_structured

NUM = re.compile(r"-?\d+(?:\.\d+)?")


class Stored:
    """A relevance judge that replays the answer the teacher kernel already got."""

    def __init__(self, answer: list[bool] | None) -> None:
        self._answer = answer

    async def relevant(self, idea, dimension, facts):  # noqa: ANN001
        return self._answer


def known_numbers(user: str) -> list[float]:
    head = user.split("EVIDENCE:")[0]
    return [float(m) for m in NUM.findall(head)][:60]


def shape_ok(a: object) -> dict | None:
    if not isinstance(a, dict) or "score" not in a:
        return None
    score, conf = a.get("score"), a.get("confidence", 0)
    if score is not None and not (
        isinstance(score, (int, float)) and 0 <= score <= 5 and (score * 2) % 1 == 0
    ):
        return None
    if not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        return None
    facts = a.get("facts", [])
    if not isinstance(facts, list) or len(facts) > 3:
        return None
    if (
        not isinstance(a.get("assessment", ""), str)
        or len(re.findall(r"[.!?](?:\s|$)", a.get("assessment", ""))) > 2
    ):
        return None
    return a


async def candidate_ok(row: dict, cand: dict) -> dict | None:
    a = shape_ok(cand["answer"])
    if a is None:
        return None
    if a["score"] is None:
        return {"score": None, "confidence": 0, "facts": [], "assessment": "no evidence"}
    facts = [
        f
        for f in a.get("facts", [])
        if isinstance(f, dict)
        and isinstance(f.get("evidence_id"), str)
        and isinstance(f.get("quote"), str)
    ]
    if not facts or len(facts) != len(a.get("facts", [])):
        return None
    found = {
        eid: EvidenceRecord(
            evidence_id=eid,
            card_name=e["name"],
            text=e["quote"],
            quote=e["quote"],
            source=e["source"],
        )
        for eid, e in row["evidence"].items()
    }
    claim = Claim(
        claim_id="c1",
        text=a.get("assessment", "")[:600] or "no assessment",
        evidence_ids=[f["evidence_id"] for f in facts],
        dimension=row["dimension"],
        facts=[Fact(evidence_id=f["evidence_id"], quote=f["quote"][:400]) for f in facts],
        idea=row["idea"],
        known_numbers=known_numbers(row["user"]),
    )
    shown = [f for f in facts]
    judge = cand.get("judge")
    if not isinstance(judge, list) or len(judge) != len(shown):
        return None
    res = await check_structured(claim, found, Stored(judge))
    if not res.supported:
        return None
    return {
        "score": a["score"],
        "confidence": a["confidence"],
        "facts": facts,
        "assessment": a.get("assessment", ""),
    }


async def main(prompts: str, teacher: str, out_dir: str, max_rows: int) -> None:
    rows = {json.loads(l)["pid"]: json.loads(l) for l in open(prompts)}
    kept, stats = [], {"no_valid": 0, "abstain_dropped": 0}
    for line in open(teacher):
        t = json.loads(line)
        row = rows.get(t["pid"])
        if row is None:
            continue
        valid = [v for v in [await candidate_ok(row, c) for c in t["cands"]] if v is not None]
        scored = [v for v in valid if v["score"] is not None]
        n_abst = sum(
            1
            for c in t["cands"]
            if isinstance(c["answer"], dict) and c["answer"].get("score") is None
        )
        if scored and len(scored) >= n_abst:
            mean = statistics.mean(v["score"] for v in scored)
            best = min(scored, key=lambda v: (abs(v["score"] - mean), -len(v["facts"])))
        elif n_abst >= max(2, len(t["cands"]) // 2 + 1):
            best = {"score": None, "confidence": 0, "facts": [], "assessment": "no evidence"}
        else:
            stats["no_valid"] += 1
            continue
        kept.append((row, best))
    abst = [k for k in kept if k[1]["score"] is None]
    scored_rows = [k for k in kept if k[1]["score"] is not None]
    keep_abst = abst[: int(0.35 * len(scored_rows) / 0.65)]
    stats["abstain_dropped"] = len(abst) - len(keep_abst)
    final = scored_rows + keep_abst
    ideas = sorted({k[0]["idea_id"] for k in final})
    val_ideas = set(ideas[::8])  # one idea in eight, by idea
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    counts = {"train": 0, "val": 0}
    with open(out / "train.jsonl", "w") as ft, open(out / "val.jsonl", "w") as fv:
        for row, ans in final:
            msgs = [
                {"role": "system", "content": row["system"]},
                {"role": "user", "content": row["user"]},
                {"role": "assistant", "content": json.dumps(ans, ensure_ascii=False)},
            ]
            part = "val" if row["idea_id"] in val_ideas else "train"
            counts[part] += 1
            (fv if part == "val" else ft).write(
                json.dumps({"pid": row["pid"], "messages": msgs}, ensure_ascii=False) + "\n"
            )
    by_dim = {}
    for row, ans in final:
        d = by_dim.setdefault(row["dimension"], [0, 0])
        d[0 if ans["score"] is not None else 1] += 1
    print(
        json.dumps(
            {
                "kept": len(final),
                "scored": len(scored_rows),
                "abstain": len(keep_abst),
                **counts,
                **stats,
                "by_dim_scored_abstain": by_dim,
            }
        )
    )


asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3], 10**9))

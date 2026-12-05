"""Measure the Validate flow on the DEVELOPMENT set (eval/dev/ideas.jsonl).

Never run this on the 74 labelled ideas. Usage (cluster up; EVAL_USER, EVAL_PASSWORD and
EVAL_IMAGE_TAG and EVAL_SCORER_MODEL set):
    uv run python eval/dev/baseline.py --out eval/results/dev-baseline-2026-12-03.json [--limit N]

One row per idea is appended to <out>.rows.jsonl as it finishes, so a run stopped by a free-tier
quota resumes with the same command. The summary is rebuilt from the rows. No verdict is inferred
here: every number comes from the card the gateway returned. The set is for measuring fixes only.
"""

import argparse
import asyncio
import collections
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import httpx
from evaluation.abstention import SCORING_FAILED, why_abstained
from evaluation.gateway import Gateway
from evaluation.labelled import LabelledItem
from evaluation.runner import RunConfig, Session, _card, _drive, _start, sign_in, slot_email

DIMS = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]


def _claim_reasons(card: dict[str, Any]) -> list[str]:
    out = []
    for c in card.get("claims") or []:
        if isinstance(c, dict) and c.get("removed"):
            r = str(c.get("reason", "removed"))
            out.append(re.sub(r":.*", "", r))  # 'name not in cited evidence: X' -> the rule only
    return out


def summarise(rows: list[dict[str, Any]], planned: int) -> dict[str, Any]:
    ok = [r for r in rows if r["status"] == "ok"]
    per_dim = {d: sum(1 for r in ok if r["scores"][d]["score"] is not None) for d in DIMS}
    why: collections.Counter[str] = collections.Counter()
    claims: collections.Counter[str] = collections.Counter()
    for r in ok:
        for d in DIMS:
            if r["scores"][d]["score"] is None:
                why[r["scores"][d]["why"]] += 1
        claims.update(r["claims_removed"])
    n = len(ok)
    return {
        "ideas_planned": planned,
        "ideas_run": len(rows),
        "ideas_ok": n,
        "ideas_not_run": planned - len(rows),
        "errors": dict(collections.Counter(r["error"] for r in rows if r["status"] != "ok")),
        "error_rows": [{"id": r["id"], "error": r["error"]} for r in rows if r["status"] != "ok"],
        "dimensions_scored": sum(per_dim.values()),
        "dimensions_possible": 6 * n,
        "share_scored": round(sum(per_dim.values()) / (6 * n), 4) if n else None,
        "scored_by_dimension": per_dim,
        "abstentions_by_reason": dict(why),
        "claims_removed_by_rule": dict(claims),
        "claims_total": sum(r["claims_total"] for r in ok),
        "verdicts": dict(collections.Counter(r["verdict"] for r in ok)),
        "seconds_mean": round(sum(r["seconds"] for r in ok) / n, 1) if n else None,
        "tokens_mean": round(sum(r["tokens"] for r in ok) / n) if n else None,
        "cost_usd_total": round(sum(r["cost_usd"] for r in ok), 5),
        "scorer_models": dict(
            sum((collections.Counter(r["scorer_models"]) for r in ok), collections.Counter())
        ),
    }


async def one(
    gateway: Gateway, session: Session, item: LabelledItem, cfg: RunConfig
) -> dict[str, Any]:
    started = time.monotonic()
    row: dict[str, Any] = {"id": item.id, "category": item.category, "status": "ok", "error": None}
    try:
        run_id = await _start(gateway, session, item, cfg)
        view = await _drive(gateway, session, item, run_id, cfg, asyncio.sleep, [])
        card = _card(view)
    except Exception as exc:  # an item that cannot finish is an error row, never a result
        row.update(status="error", error=getattr(exc, "code", type(exc).__name__))
        return row
    scores = {s["dimension"]: s for s in card.get("scores", [])}
    spent = view.get("spent") if isinstance(view.get("spent"), dict) else {}
    row.update(
        run_id=run_id,
        verdict=card["verdict"],
        scores={
            d: {
                "score": scores[d].get("score"),
                "model": scores[d].get("model"),
                "why": why_abstained(scores[d]) if scores[d].get("score") is None else None,
                "reason": str(scores[d].get("reason", ""))[:200],
            }
            for d in DIMS
        },
        claims_total=len(card.get("claims") or []),
        claims_removed=_claim_reasons(card),
        scorer_models=dict(collections.Counter(s.get("model") for s in scores.values())),
        seconds=round(time.monotonic() - started, 1),
        tokens=int(spent.get("tokens") or 0),
        cost_usd=float(spent.get("cost_usd") or 0.0),
    )
    if any(v["why"] == SCORING_FAILED for v in row["scores"].values()):
        row.update(status="error", error="scorer_error")
    pinned = os.environ.get("EVAL_SCORER_MODEL", "")
    others = {v["model"] for v in row["scores"].values() if v["score"] is not None} - {pinned}
    if pinned and others and row["status"] == "ok":
        row.update(status="error", error="other_model")  # a fallback answered: never mix models
    return row


async def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ideas", type=Path, default=Path("eval/dev/ideas.jsonl"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--base-url", default=os.environ.get("GATEWAY_URL", "http://127.0.0.1/api"))
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args(argv)
    raw = [json.loads(line) for line in args.ideas.read_text().splitlines() if line.strip()]
    items = [
        # human_verdict is a required placeholder here: no agreement is ever computed
        LabelledItem(
            id=r["id"],
            idea_text=r["idea_text"],
            profile=r["profile"],
            category=r.get("category"),
            estimated_effort_hours=r.get("estimated_effort_hours"),
            human_verdict="INSUFFICIENT_EVIDENCE",
            human_reviewed=False,
        )
        for r in raw
    ][: args.limit]
    image_tag = os.environ.get("EVAL_IMAGE_TAG", "")
    scorer_model = os.environ.get("EVAL_SCORER_MODEL", "")
    if not image_tag or not scorer_model:
        print("set EVAL_IMAGE_TAG and EVAL_SCORER_MODEL (the deployed tag and MODEL_NAME)")
        return 2
    header = {
        "ideas_sha256": hashlib.sha256(args.ideas.read_bytes()).hexdigest(),
        "image_tag": image_tag,
        "scorer_model": scorer_model,
    }
    rows_file = args.out.with_suffix(".rows.jsonl")
    latest: dict[str, dict[str, Any]] = {}  # the newest row of each idea; an error row is kept
    if rows_file.exists():
        lines = rows_file.read_text().splitlines()
        if not lines or json.loads(lines[0]).get("header") != header:
            print(f"refusing to resume {rows_file}: another ideas file, image tag or scorer model")
            return 2
        for line in lines[1:]:
            r = json.loads(line)
            latest[r["id"]] = r
    else:
        rows_file.write_text(json.dumps({"header": header}) + "\n")
    cfg = RunConfig(concurrency=1, run_tag=time.strftime("%m%d%H%M%S"), max_cost_usd=0.05)
    async with httpx.AsyncClient(base_url=args.base_url, timeout=httpx.Timeout(30.0)) as client:
        gateway = Gateway(client, retries=2)
        for item in items:
            if latest.get(item.id, {}).get("status") == "ok":
                continue
            # a fresh token per idea: one sign-in at the start expired after about an hour and
            # every idea after that was a GatewayError row (runs of 2026-12-04/05)
            session = await sign_in(
                gateway, slot_email(os.environ["EVAL_USER"], 0), os.environ["EVAL_PASSWORD"]
            )
            row = await one(gateway, session, item, cfg)
            with rows_file.open("a") as f:
                f.write(json.dumps(row) + "\n")
            latest[item.id] = row
            print(item.id, row["status"], row.get("verdict") or row.get("error"), flush=True)
            answered = [m for m in (row.get("scorer_models") or {}) if m != "unavailable"]
            if row["status"] != "ok" and row.get("error") == "scorer_error" and not answered:
                break  # no model answered (quota or outage): stop, keep the day's calls
    rows = [latest[i.id] for i in items if i.id in latest]
    summary = summarise(rows, planned=len(items))
    summary.update(header)
    summary["date"] = time.strftime("%Y-%m-%d")
    args.out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["ideas_ok"] == len(items) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))

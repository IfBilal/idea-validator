"""Replay recorded teacher answers through the claim checker with and without the idea text.

Usage: uv run python eval/dev/replay_claims.py --out eval/results/claim-replay-<date>.json
Uses the offline lexical judge (no model call). Rows: jobs/finetune/data/teacher_labels.jsonl.gz
(scored answers only); each evidence passage is read back from the recorded prompt.
"""

import argparse
import asyncio
import collections
import gzip
import html
import json
import re
from pathlib import Path

from svc_critic.models.evidence import EvidenceRecord
from svc_critic.services.claims import ClaimChecker
from svc_critic.services.entailment import LexicalOverlapJudge

from common.schemas import Claim, ClaimCheckRequest

BLOCK = re.compile(r'<evidence id="([^"]+)">(.*?)</evidence>', re.S)
IDEA = re.compile(r"^IDEA: (.*)$", re.M)


class Source:
    def __init__(self, records: dict[str, EvidenceRecord]) -> None:
        self.records = records

    async def fetch_evidence(self, ids):  # type: ignore[no-untyped-def]
        return {i: self.records[i] for i in ids if i in self.records}


async def run(rows: list[dict], with_idea: bool) -> tuple[int, collections.Counter]:
    kept, why = 0, collections.Counter()
    for r in rows:
        t = r["teacher"]
        if not isinstance(t, dict) or t.get("score") is None:
            continue
        ev = {
            i: EvidenceRecord(evidence_id=i, card_name=None, text=html.unescape(q))
            for i, q in BLOCK.findall(r["user"])
        }
        ids = [i for i in t.get("evidence_ids", []) if i in ev]
        if not ids:
            why["no valid evidence id"] += 1
            continue
        idea = IDEA.search(r["user"])
        claim = Claim(
            claim_id="c", text=str(t.get("reason", ""))[:600], evidence_ids=ids, dimension=r["dim"]
        )
        req = ClaimCheckRequest(
            run_id="replay",
            claims=[claim],
            idea_text=idea.group(1) if (idea and with_idea) else None,
        )
        (res,) = (await ClaimChecker(Source(ev), LexicalOverlapJudge()).check(req)).results
        if res.supported:
            kept += 1
        else:
            why[re.sub(r":.*", "", res.reason)] += 1
    return kept, why


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    with gzip.open("jobs/finetune/data/teacher_labels.jsonl.gz", "rt") as f:
        rows = [json.loads(line) for line in f]
    out = {}
    for name, flag in (("without_idea", False), ("with_idea", True)):
        kept, why = await run(rows, flag)
        out[name] = {"kept": kept, "removed_by_reason": dict(why)}
    out["rows_scored"] = sum(
        1 for r in rows if isinstance(r["teacher"], dict) and r["teacher"].get("score") is not None
    )
    args.out.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

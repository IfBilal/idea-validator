"""Replay the claims of the dev-set cards through the claim checker, before and after a rule change.

Input: cards fetched from the gateway for the 20 ok rows of eval/results/dev-baseline-kaggle-*.json
(file given as argv[1], a list of {"id", "idea", "card"}); evidence texts from M6 (argv[2] base url,
INTERNAL_TOKEN in the environment). The support judge is the deterministic LexicalOverlapJudge, not
the live LLM judge, so the absolute counts differ from the live run; the before/after difference
of one rule is what this measures. Run: python replay_critic_dev.py cards.json http://127.0.0.1:18095
"""

import asyncio
import collections
import json
import os
import re
import sys
import urllib.request

from svc_critic.models.evidence import EvidenceRecord
from svc_critic.services import competitors, entities
from svc_critic.services.claims import ClaimChecker
from svc_critic.services.entailment import LexicalOverlapJudge

from common.schemas import Claim

with open(sys.argv[1]) as handle:
    cards = json.load(handle)
base, token = sys.argv[2], os.environ["INTERNAL_TOKEN"]
claims = [(x["id"], c) for x in cards for c in x["card"].get("claims") or []]
ids = sorted({e for _, c in claims for e in c["evidence_ids"]})
req = urllib.request.Request(  # noqa: S310 (an internal http URL given by the operator)
    base + "/evidence/batch",
    json.dumps({"ids": ids}).encode(),
    {"X-Internal-Token": token, "content-type": "application/json"},
)
items = json.load(urllib.request.urlopen(req, timeout=120))["items"]  # noqa: S310
records = {
    i["evidence_id"]: EvidenceRecord(
        evidence_id=i["evidence_id"], card_name=i.get("card_name"), text=i.get("text") or i["quote"]
    )
    for i in items
}


class Source:
    async def fetch_evidence(self, wanted):
        return {e: records[e] for e in wanted if e in records}


async def run(label: str) -> collections.Counter:
    checker = ClaimChecker(Source(), LexicalOverlapJudge())
    out: collections.Counter = collections.Counter()
    for _, c in claims:
        text = re.sub(r"\s*\[model[^\]]*\]\s*$", "", c["text"])
        claim = Claim(
            claim_id=c["claim_id"],
            text=text,
            evidence_ids=c["evidence_ids"],
            dimension=c["dimension"],
        )
        res = (await checker.check_claims([claim]))[0]
        out["supported" if res.supported else res.reason.split(":")[0]] += 1
    print(label, dict(out))
    return out


async def main() -> None:
    after = await run("after (current code)")
    old_competitor, old_entity = competitors._EVIDENCE_REF, entities._EVIDENCE_LABEL
    competitors._EVIDENCE_REF = re.compile(r"(?!)")  # the rule as on main: nothing is a label
    entities._EVIDENCE_LABEL = re.compile(r"E\d{1,2}")
    before = await run("before (main)")
    competitors._EVIDENCE_REF, entities._EVIDENCE_LABEL = old_competitor, old_entity
    print("claims", len(claims), "supported before/after", before["supported"], after["supported"])


asyncio.run(main())

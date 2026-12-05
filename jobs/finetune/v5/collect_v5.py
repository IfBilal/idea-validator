"""Collect the real inputs of the scorer for a list of ideas: evidence (the production query plan over the
live KB, merged to 30 items) and the analyst's features. Runs inside the cluster, e.g.

  kubectl -n idea-validator exec -i deploy/orchestrator -- sh -c 'cat > /tmp/ideas_all.json' < ideas.json
  kubectl -n idea-validator exec -i deploy/orchestrator -- python - < jobs/finetune/v5/collect_v5.py

Reads /tmp/ideas_all.json ([{id, split, idea_text, profile}]), writes /tmp/collected.jsonl.
No model call is made: the point is that training prompts have the shape the live scorer sees.
"""

import asyncio
import json
import os

import httpx
from common.schemas import EvidenceItem
from svc_orchestrator.services import builders

H = {"X-Internal-Token": os.environ["INTERNAL_TOKEN"]}
MAX_EVIDENCE = 30


async def search(c: httpx.AsyncClient, query: str, sources: tuple[str, ...]) -> list[EvidenceItem]:
    body = {
        "query": query,
        "k": 10,
        "mode": "hybrid",
        "rerank": True,
        "filters": {"sources": list(sources)},
    }
    r = await c.post("http://kb:8000/search", json=body, headers=H, timeout=180)
    r.raise_for_status()
    out = []
    for raw in r.json()["items"]:
        try:
            out.append(EvidenceItem.model_validate(raw))
        except Exception:
            continue
    return out


async def one(c: httpx.AsyncClient, sem: asyncio.Semaphore, idea: dict) -> dict | None:
    async with sem:
        try:
            plan = builders.evidence_plan(idea["idea_text"])
            batches = await asyncio.gather(*(search(c, q, s) for q, s in plan))
            items = builders.merge_evidence(batches)[:MAX_EVIDENCE]
            body = {
                "idea_text": idea["idea_text"],
                "evidence_ids": [i.evidence_id for i in items],
                "profile": idea["profile"],
            }
            r = await c.post("http://analyst:8000/features", json=body, headers=H, timeout=180)
            r.raise_for_status()
            return {**idea, "evidence": builders.scorer_evidence(items), "features": r.json()}
        except Exception as exc:  # one bad idea must not stop the batch
            print("skip", idea["id"], str(exc)[:80], flush=True)
            return None


async def main() -> None:
    ideas = json.load(open("/tmp/ideas_all.json"))
    sem = asyncio.Semaphore(int(os.environ.get("CONCURRENCY", "2")))
    async with httpx.AsyncClient() as c:
        done = 0
        with open(os.environ.get("OUT", "/tmp/collected.jsonl"), "w") as f:
            for coro in asyncio.as_completed([one(c, sem, i) for i in ideas]):
                row = await coro
                if row:
                    f.write(json.dumps(row) + "\n")
                done += 1
                if done % 25 == 0:
                    print("collected", done, flush=True)


asyncio.run(main())

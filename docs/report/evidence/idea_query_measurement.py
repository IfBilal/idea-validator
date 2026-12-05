# ruff: noqa: E501, ASYNC240  (one-off measurement script, long table lines)
"""Old vs new evidence plan on 12 development ideas, scored against AI grades (issue #269).

  PYTHONPATH=. uv run python docs/report/evidence/idea_query_measurement.py pool > POOL
  PYTHONPATH=. uv run python docs/report/evidence/idea_query_measurement.py score GRADES
POOL and GRADES: the idea-queries-2026-12-05.* files next to this script. pool builds the
index with the real models (minutes); score needs no models.

Offline: real FastEmbed models, in-memory Qdrant, committed snapshot, hybrid+rerank, k=10 cards per
query, merged and capped at 30 cards like production (MAX_EVIDENCE). Old plan: query order merge.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

import yaml
from svc_kb.services.models import FastEmbedModels
from svc_orchestrator.services import builders

from eval.retrieval.metrics import recall_at, reciprocal_rank_at
from eval.retrieval.runner import SNAPSHOTS, build_index, load_cards, ranked_cards

IDEAS = [f"D{n:03d}" for n in range(1, 24, 2)]  # odd ids D001..D023: 9 small, 2 crowded, 1 huge
CAP = 30
POOL = "docs/report/evidence/idea-queries-2026-12-05.pool.json"
SNAPSHOT = SNAPSHOTS / "cards-20261201.jsonl.gz"
PRE_282 = (
    "problem: ",
    "competitors and alternatives to ",
    "complaints and frustrations about ",
    "demand: people looking for ",
)


def merge(lists: list[list[str]], by_rank: bool) -> list[str]:
    if not by_rank:
        return list(dict.fromkeys(c for lst in lists for c in lst))[:CAP]
    out = [lst[r] for r in range(10) for lst in lists if r < len(lst)]
    return list(dict.fromkeys(out))[:CAP]


async def pool() -> None:
    cards = {c["id"]: c for c in load_cards(SNAPSHOT)}
    index = await build_index(
        list(cards.values()), FastEmbedModels(os.environ.get("FASTEMBED_CACHE_PATH"))
    )
    ideas = {
        json.loads(line)["id"]: json.loads(line)["idea_text"]
        for line in Path("eval/dev/ideas.jsonl").read_text().splitlines()
    }
    rows = {}
    for iid in IDEAS:
        text = ideas[iid]
        base = " ".join(text.split())[: builders.QUERY_CHARS]
        old_q = [p + base for p in PRE_282]
        new_q = [(q, s) for q, s in builders.evidence_plan(text) if s == builders.MARKET_SOURCES]

        async def run(q: str, src: tuple[str, ...] | None) -> list[str]:
            f = {"sources": list(src)} if src else {}
            return await ranked_cards(index, {"query": q, "filters": f}, "hybrid+rerank", 10)

        old = merge([await run(q, None) for q in old_q], by_rank=False)
        new = merge([await run(q, s) for q, s in new_q], by_rank=True)
        rows[iid] = {
            "idea": text,
            "old_queries": old_q,
            "new_queries": [q for q, _ in new_q],
            "old": old,
            "new": new,
        }
    seen = {c for r in rows.values() for c in r["old"] + r["new"]}
    print(
        json.dumps(
            {
                "ideas": rows,
                "cards": {
                    c: {
                        "name": cards[c]["name"],
                        "source": cards[c]["source"],
                        "text": " ".join(cards[c]["text"].split())[:260],
                    }
                    for c in sorted(seen)
                },
            },
            indent=1,
        )
    )


def score(path: str) -> None:
    pooled = json.loads(Path(POOL).read_text())
    grades = yaml.safe_load(Path(path).read_text())  # {idea_id: {card_id: [grade, reason]}}
    rows = pooled["ideas"]
    print(
        "| plan | R@5 | R@10 | MRR@10 | relevant share of top-30 | relevant in top-30 / cards |\n|---|---|---|---|---|---|"
    )
    per = {}
    for plan in ("old", "new"):
        r5, r10, mrr, share, hit, tot = [], [], [], [], 0, 0
        for iid, row in rows.items():
            rel = {c: g[0] for c, g in grades[iid].items() if g[0] >= 1}
            ranked = row[plan]
            if rel:  # an idea with no relevant card in the pool has no recall; reported separately
                r5.append(recall_at(ranked, rel, 5))
                r10.append(recall_at(ranked, rel, 10))
            mrr.append(reciprocal_rank_at(ranked, rel, 10))
            h = sum(c in rel for c in ranked)
            hit += h
            tot += len(ranked)
            share.append(h / len(ranked))
            per.setdefault(iid, {})[plan] = (
                h,
                len(ranked),
                recall_at(ranked, rel, 5),
                reciprocal_rank_at(ranked, rel, 10),
            )
        m = lambda v: sum(v) / len(v)  # noqa: E731
        print(
            f"| {plan} | {m(r5):.3f} | {m(r10):.3f} | {m(mrr):.3f} | {hit / tot:.3f} | {hit}/{tot} |"
        )
    print(
        "\n| idea | old rel/n | new rel/n | old R@5 | new R@5 | old RR | new RR |\n|---|---|---|---|---|---|---|"
    )
    for iid, p in per.items():
        o, n = p["old"], p["new"]
        f = lambda x: "-" if x is None else f"{x:.2f}"  # noqa: E731
        print(
            f"| {iid} | {o[0]}/{o[1]} | {n[0]}/{n[1]} | {f(o[2])} | {f(n[2])} | {o[3]:.2f} | {n[3]:.2f} |"
        )


if __name__ == "__main__":
    asyncio.run(pool()) if sys.argv[1] == "pool" else score(sys.argv[2])

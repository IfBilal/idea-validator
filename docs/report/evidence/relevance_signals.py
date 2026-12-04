"""Which score tells a relevant card from an irrelevant one? (issue #271, relevance of cited cards)

For every hand-labelled retrieval query (eval/retrieval/queries.yaml) take the top 10 cards of
hybrid+rerank search on the labelled snapshot and compare three signals against the labels:
the reranker score, the share of the query's content words found in the card (name plus the first
1,500 characters), and the same share against the name only. A card is relevant when the query
labels it (grade 1 or 2); every other pooled card counts as not relevant, which understates
precision (pooled labels) the same way for each signal.

Run: uv run python docs/report/evidence/relevance_signals.py   (writes the .json next to this file)
"""

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from svc_kb.services.models import FastEmbedModels  # noqa: E402

from common.grounding import content_words  # noqa: E402
from eval.retrieval.runner import (  # noqa: E402
    build_index,
    labelled_snapshot,
    load_cards,
    load_queries,
    to_filters,
)

OUT = Path(__file__).with_name("relevance-signals-2026-12-04.json")


async def main() -> None:
    cards = load_cards(labelled_snapshot())
    by = {c["id"]: c for c in cards}
    index = await build_index(cards, FastEmbedModels(os.environ.get("FASTEMBED_CACHE_PATH")))
    rows = []
    for q in load_queries()["queries"]:
        if not q.get("relevant"):
            continue
        hits = await index.search(
            q["query"], mode="hybrid+rerank", k=40, filters=to_filters(q.get("filters") or {})
        )
        seen: dict[str, object] = {}
        for h in hits:
            seen.setdefault(h.card_id, h)
        words = content_words(q["query"])
        for cid, h in list(seen.items())[:10]:
            card = by[cid]
            body = content_words(card["name"] + " " + card["text"][:1500])
            name = content_words(card["name"])
            rows.append(
                {
                    "q": q["id"],
                    "card": cid,
                    "rel": int(q["relevant"].get(cid, 0)),
                    "rerank": h.score,  # type: ignore[attr-defined]
                    "ov": len(words & body) / max(1, len(words)),
                    "ov_name": len(words & name) / max(1, len(words)),
                    "n": len(words & body),
                }
            )
    OUT.write_text(json.dumps(rows))
    print(len(rows), "rows ->", OUT)


if __name__ == "__main__":
    asyncio.run(main())

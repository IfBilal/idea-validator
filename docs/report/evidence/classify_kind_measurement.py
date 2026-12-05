"""Before/after of ``classify_kind`` over the snapshot (issue #268). Read-only, offline.

Rebuilds a RawItem from each card (title = name, text = the body after the name) and applies the new
rule. Prints counts by source and kind, then a seeded sample of the cards whose kind changes.
Usage: uv run python docs/report/evidence/classify_kind_measurement.py [--show]
"""

import gzip
import json
import random
import sys
from collections import Counter

from ingestion.mappers import classify_kind
from ingestion.models import RawItem

with gzip.open("data/snapshots/cards-20261201.jsonl.gz", "rt") as handle:
    cards = [json.loads(line) for line in handle]


def body_of(card: dict) -> str:
    text = card.get("text") or ""
    name = card.get("name") or ""
    return text[len(name) :].lstrip() if text.startswith(name) else text


def new_kind(card: dict) -> str:
    if card["kind"] == "product":
        # the snapshot lost the 'Show HN:' title prefix that made these products; the mapper's
        # title guard keeps them products, so they are not re-judged here
        return "product"
    item = RawItem.model_validate(
        {
            "source": card["source"],
            "url": card["url"],
            "title": card["name"] or "",
            "text": body_of(card),
            "metadata": {},
        }
    )
    return classify_kind(item)


after = [new_kind(c) for c in cards]
print("cards", len(cards))
print("| source | kind before | kind after | n |")
for (src, before, now), n in sorted(
    Counter((c["source"], c["kind"], k) for c, k in zip(cards, after, strict=True)).items()
):
    print(f"| {src} | {before} | {now} | {n} |")
changed = [(c, k) for c, k in zip(cards, after, strict=True) if c["kind"] != k]
print("changed", len(changed), Counter((c["kind"], k) for c, k in changed))
if "--show" in sys.argv:
    random.Random(268).shuffle(changed)  # noqa: S311
    for i, (c, k) in enumerate(changed[:40]):
        print(f"\n#{i} {c['id']} {c['source']} {c['kind']} -> {k}\nTITLE: {c['name']}")
        print("BODY:", body_of(c)[:500].replace("\n", " "))

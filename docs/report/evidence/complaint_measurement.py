"""Measure how many existing cards express a complaint in their body (issue #268, step 1).

A deterministic rule over name plus the first 1,500 characters of the full text: one strong pain
phrase, or two weak ones. Prints the flagged cards so they can be judged by hand.
Usage: uv run python docs/report/evidence/complaint_measurement.py
"""

import gzip
import json
import re
from collections import Counter

STRONG = re.compile(
    r"\b(?:i|we) (?:hate|can'?t stand|cannot stand|am struggling"
    r"|keep (?:running into|getting|hitting))\b"
    r"|\bfrustrat|\bannoying\b|\bpain(?:ful| point)s?\b|\bwaste of time\b|\bnightmare\b"
    r"|\bfed up\b|\bsucks?\b|\bterrible\b",
    re.IGNORECASE,
)
WEAK = re.compile(
    r"\b(?:doesn'?t|does not|isn'?t|is not|won'?t|can'?t|cannot|don'?t) "
    r"(?:work|working|support|let me|allow|handle|find)\b|\bnot working\b|\bbroken\b|\bbuggy\b"
    r"|\bslow\b|\btoo (?:slow|expensive|complicated|hard)\b"
    r"|\bno (?:way|good|easy) (?:to|way|option)\b"
    r"|\bwish (?:there|it|i|someone)\b|\bwhy (?:can'?t|doesn'?t|is there no)\b"
    r"|\blose[s]? (?:structure|data|formatting)\b",
    re.IGNORECASE,
)


def flagged(card: dict) -> bool:
    body = card.get("text") or card.get("summary") or ""  # the text field holds the full body
    text = f"{card.get('name') or ''} . {body}"[:1500]
    strong = {m.group(0).lower() for m in STRONG.finditer(text)}
    weak = {m.group(0).lower() for m in WEAK.finditer(text)}
    return len(strong) >= 1 or len(weak) >= 2


with gzip.open("data/snapshots/cards-20261201.jsonl.gz", "rt") as handle:
    cards = [json.loads(line) for line in handle]
hits = [c for c in cards if flagged(c)]
print("cards", len(cards), "flagged", len(hits))
print(Counter((c["source"], c["kind"]) for c in hits))
for c in hits:
    print(c["id"], c["source"], c["kind"], "|", (c["name"] or "")[:70])

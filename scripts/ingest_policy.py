"""Post data/policy/policy_cards.json to M6 /ingest as source `policy` (ADR-017).

Run inside the cluster network, e.g.
  kubectl -n idea-validator exec -i deploy/orchestrator -- env INGEST_TOKEN=... python - < scripts/ingest_policy.py
INTERNAL_TOKEN comes from the pod. Prints one line per card: created, changed or unchanged.
"""

import json
import os
import urllib.request
from datetime import date
from pathlib import Path

KB = os.environ.get("KB_URL", "http://kb:8000")
HERE = Path(__file__).resolve().parent if "__file__" in globals() else Path(".")
CARDS = Path(os.environ.get("POLICY_CARDS", HERE.parent / "data/policy/policy_cards.json"))


def card(entry: dict) -> dict:
    text = "\n\n".join(entry["passages"])
    return {
        "name": entry["name"],
        "summary": entry["passages"][0][:290],
        "source": "policy",
        "kind": "discussion",
        "url": entry["url"],
        "fetched_at": entry.get("retrieved", date.today().isoformat()),
        "text": text,
        "niche_tags": ["policy"],
        "stage": "unknown",
    }


def main() -> None:
    entries = json.loads(CARDS.read_text())
    headers = {
        "Content-Type": "application/json",
        "X-Internal-Token": os.environ["INTERNAL_TOKEN"],
        "X-Ingest-Token": os.environ["INGEST_TOKEN"],
    }
    for start in range(0, len(entries), 25):
        batch = entries[start : start + 25]
        body = json.dumps({"cards": [card(e) for e in batch]}).encode()
        req = urllib.request.Request(f"{KB}/ingest", data=body, headers=headers, method="POST")  # noqa: S310
        with urllib.request.urlopen(req, timeout=600) as resp:  # noqa: S310  # noqa: S310
            results = json.load(resp)["results"]
        for entry, res in zip(batch, results, strict=True):
            state = "created" if res["created"] else "changed" if res["changed"] else "unchanged"
            print(state, res["card_id"], entry["name"])


main()

"""Agreement between the human labels and an AI label set (Cohen's kappa and a confusion matrix).

Usage: python eval/labelled/compare_labels.py [human.jsonl] [other.jsonl]
Defaults: labelled_set.jsonl (human) against labelled_set.ai.jsonl (AI). Both need ``id`` and
``human_verdict``. The numbers are agreement with a person, not accuracy of the verdict engine.
"""

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
VERDICTS = ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE")


def load(path: Path) -> dict[str, str]:
    rows = (json.loads(line) for line in path.read_text().splitlines() if line.strip())
    return {r["id"]: r["human_verdict"] for r in rows}


def kappa(a: list[str], b: list[str]) -> tuple[float, float]:
    """(observed agreement, Cohen's kappa). Kappa is 1.0 when both sides use one label only."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[v] * cb[v] for v in VERDICTS) / (n * n)
    return observed, 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def confusion(a: list[str], b: list[str]) -> dict[str, list[int]]:
    pairs = Counter(zip(a, b, strict=True))
    return {row: [pairs[(row, col)] for col in VERDICTS] for row in VERDICTS}


def main() -> None:
    human_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "labelled_set.jsonl"
    other_path = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "labelled_set.ai.jsonl"
    human, other = load(human_path), load(other_path)
    ids = sorted(set(human) & set(other))
    a, b = [human[i] for i in ids], [other[i] for i in ids]
    observed, k = kappa(a, b)
    print(f"{len(ids)} shared items: agreement {observed:.3f}, Cohen's kappa {k:.3f}")
    print(f"rows: {human_path.name}, columns: {other_path.name}; order {VERDICTS}")
    for row, counts in confusion(a, b).items():
        print(f"{row:<22} {counts}")


if __name__ == "__main__":
    main()

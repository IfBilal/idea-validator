"""Worked examples in every rubrics/*@v2.yaml are real: one per level, quotes copied from the KB snapshot."""

import gzip
import json
import re
from pathlib import Path

import pytest

from svc_validators.services.rubrics import load_rubric

ROOT = Path(__file__).resolve().parents[4]
RUBRICS = ROOT / "rubrics"
V2_FILES = sorted(RUBRICS.glob("*@v2.yaml"))
DIMENSIONS = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
EVIDENCE_ID = re.compile(r"^card_[0-9a-f]{8,12}#c\d+$")
PROFILE_DIMENSIONS = {"feasibility", "learning"}
MAX_EXAMPLE_CHARS = 1200
MAX_QUOTE_CHARS = 200


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _cards() -> dict[str, str]:
    snapshot = sorted((ROOT / "data" / "snapshots").glob("cards-*.jsonl.gz"))[-1]
    cards: dict[str, str] = {}
    with gzip.open(snapshot, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            cards[row["id"]] = _norm(row["text"])
    return cards


CARDS = _cards()


def test_all_six_v2_rubrics_exist() -> None:
    assert [path.name for path in V2_FILES] == sorted(f"{d}@v2.yaml" for d in DIMENSIONS)


@pytest.mark.parametrize("dimension", DIMENSIONS)
def test_examples_cover_every_level_once_with_real_evidence(dimension: str) -> None:
    rubric = load_rubric(RUBRICS, dimension, 2)
    assert rubric.id == f"{dimension}@v2"
    examples = rubric.examples
    assert len(examples) == 6
    assert sorted(example["level"] for example in examples) == [0, 1, 2, 3, 4, 5]

    for example in examples:
        level = example["level"]
        assert example["expected"]["score"] == level
        assert len(json.dumps(example, ensure_ascii=False)) < MAX_EXAMPLE_CHARS
        evidence_ids = example["expected"]["evidence_ids"]
        assert evidence_ids, f"{dimension} level {level}: no evidence"
        for evidence_id in evidence_ids:
            assert EVIDENCE_ID.match(evidence_id), evidence_id

        shown = example["input"]["evidence"]
        assert [item["id"] for item in shown] == evidence_ids
        assert example["input"]["idea"].strip()
        if dimension in PROFILE_DIMENSIONS:
            assert example["input"]["profile"].strip()

        for item in shown:
            card_id = item["id"].split("#", 1)[0]
            assert card_id in CARDS, f"{item['id']} not in the snapshot"
            quote = _norm(item["quote"])
            assert 0 < len(quote) < MAX_QUOTE_CHARS
            assert quote in CARDS[card_id], (
                f"{dimension} level {level}: quote not verbatim in {card_id}"
            )

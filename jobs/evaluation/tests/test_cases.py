"""Tuning cases are rebuilt from a run's verdict card and kept only if the real M11 engine
reproduces that card's verdict from them (otherwise tuning would learn from a wrong picture)."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from evaluation.cases import _counts, build_case
from evaluation.labelled import LabelledItem
from evaluation.tuning import TuningCase, load_cases
from svc_verdict.services.engine import run_core
from svc_verdict.services.engine_config import parse_engine_config

ROOT = Path(__file__).resolve().parents[3]
CARD: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/live_card_pivot.json").read_text()
)
CFG = parse_engine_config(yaml.safe_load((ROOT / "config/verdict.yaml").read_text()))
PROFILE = {
    "user_id": "x",
    "skills": ["python"],
    "hours_per_week": 10,
    "weeks_available": 8,
    "team_size": 1,
    "compute": "laptop",
    "goal": "course_project",
    "interests": ["devtools"],
    "version": 1,
}


def item(**over: Any) -> LabelledItem:
    base: dict[str, Any] = {
        "id": "L1",
        "idea_text": "an idea",
        "profile": PROFILE,
        "human_verdict": "GO",
    }
    return LabelledItem(**{**base, **over})


def test_the_real_live_card_round_trips_through_the_real_engine() -> None:
    case = build_case(item(estimated_effort_hours=40), CARD, CFG)
    assert case is not None
    assert isinstance(case, dict)
    parsed = TuningCase.model_validate(case)
    core = run_core(parsed.input, CFG)
    assert core.verdict == CARD["verdict"] == "PIVOT"


def test_the_case_carries_the_humans_verdict_and_review_flag() -> None:
    case = build_case(
        item(human_verdict="NO-GO", human_reviewed=False, labelled_by="claude-ai"), CARD, CFG
    )
    assert case is not None
    assert case["human_verdict"] == "NO-GO" and case["human_reviewed"] is False
    assert case["id"] == "L1"


def test_an_abstaining_dimension_stays_an_abstention() -> None:
    card = copy.deepcopy(CARD)
    for s in card["scores"]:
        if s["dimension"] == "risk":
            s.update(score=None, confidence=0.0, evidence_ids=[])
    case = build_case(item(), card, CFG)
    # the engine may give a different verdict now: the case is only kept if it matches the card
    if case is not None:
        risk = next(s for s in case["input"]["scores"] if s["dimension"] == "risk")
        assert risk["score"] is None


def test_a_failed_feasibility_gate_is_reproduced() -> None:
    card = copy.deepcopy(CARD)
    card.update(verdict="NO-GO")
    card["gates"] = {**card["gates"], "feasibility": "fail"}
    case = build_case(item(), card, CFG)
    assert case is not None
    parsed = TuningCase.model_validate(case)
    core = run_core(parsed.input, CFG)
    assert core.verdict == "NO-GO"
    assert parsed.input.gate_inputs.estimated_effort_hours > 80  # 10 h x 8 weeks x 1 person


def test_a_card_the_engine_cannot_reproduce_gives_no_case() -> None:
    card = copy.deepcopy(CARD)
    card["verdict"] = "GO"  # the stored verdict disagrees with what the engine computes
    assert build_case(item(), card, CFG) is None


@pytest.mark.parametrize("drop", ["scores", "gates"])
def test_a_card_without_what_is_needed_gives_no_case(drop: str) -> None:
    card = copy.deepcopy(CARD)
    del card[drop]
    assert build_case(item(), card, CFG) is None


def test_a_card_with_five_scores_gives_no_case() -> None:
    card = copy.deepcopy(CARD)
    card["scores"] = card["scores"][:5]
    assert build_case(item(), card, CFG) is None


def test_a_case_survives_the_jsonl_round_trip_through_the_tuning_loader(tmp_path: Path) -> None:
    case = build_case(item(), CARD, CFG)
    assert case is not None
    path = tmp_path / "cases.jsonl"
    path.write_text(json.dumps(case) + "\n")
    (loaded,) = load_cases(path)
    assert loaded.id == "L1" and loaded.human_reviewed is True


def test_the_case_uses_the_gate_inputs_the_live_run_recorded_not_the_labelled_estimate() -> None:
    """The live gate is fed M7's own effort estimate, not the labelled one. Rebuilding the case with
    the labelled estimate (10,000 h) replays a different verdict and drops the case (13 of 74 in the
    2026-12-03 run), so the card's own recorded M11 input is used when it has one."""
    live = copy.deepcopy(CARD)
    effort = 40.0
    sources, platforms = _counts(live["scores"]) or (0, 0)
    live["verdict_input"] = {
        "gate_inputs": {
            "n_sources": sources,
            "n_platforms": platforms,
            "estimated_effort_hours": effort,
            "risk_blocker": None,
            "duplicate_of": None,
        }
    }
    case = build_case(item(estimated_effort_hours=10_000), live, CFG)
    assert case is not None
    assert case["input"]["gate_inputs"]["estimated_effort_hours"] == effort
    # without the recorded input the labelled estimate would make the replay fail the feasibility gate
    assert build_case(item(estimated_effort_hours=10_000), CARD, CFG) is None

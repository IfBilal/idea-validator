"""Tuning cases from a run: rebuild the M11 input of one idea out of the verdict card it produced.

The card carries every dimension score (with its confidence and features) and the result of each
gate. The labelled item carries the student's profile. A case is kept only when the real M11
engine, fed the rebuilt input, gives the same verdict as the card: otherwise the reconstruction is
wrong somewhere and tuning on it would be tuning on a fiction.
"""

from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError
from svc_verdict.models.inputs import EngineInput
from svc_verdict.services.engine import run_core
from svc_verdict.services.engine_config import EngineConfig

from common.schemas.types import DIMENSIONS
from evaluation.labelled import LabelledItem

RECORDED_BLOCKER = "recorded_blocker"  # the card says the risk gate failed; the token is not kept
RECORDED_DUPLICATE = "recorded_duplicate"


def _counts(scores: list[Mapping[str, Any]]) -> tuple[int, int] | None:
    """(n_sources, n_platforms) as the evidence features of the scorers state them."""
    sources = platforms = None
    for s in scores:
        feats = s.get("features")
        if not isinstance(feats, Mapping):
            continue
        if isinstance(feats.get("n_sources"), int | float) and sources is None:
            sources = int(feats["n_sources"])
        if isinstance(feats.get("n_platforms"), int | float) and platforms is None:
            platforms = int(feats["n_platforms"])
    return (sources, platforms) if sources is not None and platforms is not None else None


def _recorded_gate_inputs(card: Mapping[str, Any]) -> dict[str, Any] | None:
    """The gate inputs M3 really sent to M11, when the card carries them.

    The live gate is fed M7's own effort estimate, so rebuilding the effort from the labelled item
    replays another verdict."""
    recorded = card.get("verdict_input")
    gate = recorded.get("gate_inputs") if isinstance(recorded, Mapping) else None
    if not isinstance(gate, Mapping):
        return None
    keys = ("n_sources", "n_platforms", "estimated_effort_hours", "risk_blocker", "duplicate_of")
    if not all(k in gate for k in keys):
        return None
    effort = gate["estimated_effort_hours"]
    if isinstance(effort, bool) or not isinstance(effort, int | float):
        return None
    return {k: gate[k] for k in keys}


def _effort(item: LabelledItem, feasibility_failed: bool) -> float:
    profile = item.profile
    available = (
        float(profile["hours_per_week"])
        * float(profile["weeks_available"])
        * float(profile["team_size"])
    )
    if feasibility_failed:
        return available * 2 + 1  # any value over the hours the student has
    if item.estimated_effort_hours is not None:
        return item.estimated_effort_hours
    return available / 2  # no recorded answer: comfortably feasible


def build_case(
    item: LabelledItem, card: Mapping[str, Any], cfg: EngineConfig
) -> dict[str, Any] | None:
    """The tuning case for ``item``, or ``None`` if it cannot be rebuilt faithfully."""
    raw_scores = card.get("scores")
    gates = card.get("gates")
    if not isinstance(raw_scores, list) or not isinstance(gates, Mapping):
        return None
    if sorted(str(s.get("dimension")) for s in raw_scores if isinstance(s, Mapping)) != sorted(
        DIMENSIONS
    ):
        return None
    counts = _counts([s for s in raw_scores if isinstance(s, Mapping)])
    if counts is None:
        return None
    payload: dict[str, Any] = {
        "profile": {
            "goal": item.profile["goal"],
            "hours_per_week": item.profile["hours_per_week"],
            "weeks_available": item.profile["weeks_available"],
            "team_size": item.profile["team_size"],
        },
        "scores": [
            {
                "dimension": s["dimension"],
                "score": s.get("score"),
                "confidence": s.get("confidence", 0.0),
                "evidence_ids": list(s.get("evidence_ids") or []),
            }
            for s in raw_scores
        ],
        "gate_inputs": _recorded_gate_inputs(card)
        or {
            "n_sources": counts[0],
            "n_platforms": counts[1],
            "estimated_effort_hours": _effort(item, gates.get("feasibility") == "fail"),
            "risk_blocker": RECORDED_BLOCKER if gates.get("risk") == "fail" else None,
            "duplicate_of": RECORDED_DUPLICATE if gates.get("duplicate") == "fail" else None,
        },
    }
    try:
        engine_input = EngineInput.model_validate({"idea_id": item.id, **payload})
        replayed = run_core(engine_input, cfg).verdict
    except (ValidationError, KeyError, TypeError, ValueError):
        return None
    if replayed != card.get("verdict"):
        return None
    return {
        "id": item.id,
        "input": payload,
        "human_verdict": item.human_verdict,
        "human_reviewed": item.human_reviewed,
    }

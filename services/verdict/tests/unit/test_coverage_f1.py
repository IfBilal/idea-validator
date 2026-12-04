"""m11@v2 (plan F1, approved by Bilal 2026-12-03): a verdict needs 4 of 6 dimensions scored.

Weights of the scored dimensions are renormalised to 100, confidence is taken over the scored
dimensions, and GO needs demand, competition, differentiation, feasibility and risk all scored
(only learning may be missing). Gates still come first. Nothing here invents a score.
"""

from collections.abc import Callable
from itertools import combinations

import pytest
from conftest import GOOD

from common.schemas.types import DIMENSIONS
from svc_verdict.models.inputs import EngineInput
from svc_verdict.services.engine import evaluate, run_core, weighted_score
from svc_verdict.services.engine_config import EngineConfig
from svc_verdict.services.whatif import suggest

Build = Callable[..., EngineInput]
REQUIRED = ("demand_pain", "competition", "differentiation", "feasibility", "risk")


def only(
    scored: tuple[str, ...], values: dict[str, float] | None = None
) -> dict[str, float | None]:
    base = values or GOOD
    return {d: (base[d] if d in scored else None) for d in DIMENSIONS}


@pytest.mark.parametrize("scored", [(), ("demand_pain",), REQUIRED[:3]])
def test_fewer_than_four_scored_is_insufficient_evidence(
    build: Build, cfg: EngineConfig, scored: tuple[str, ...]
) -> None:
    core = run_core(build(scores=only(scored)), cfg)
    assert core.verdict == "INSUFFICIENT_EVIDENCE"
    assert core.score is None and core.confidence is None
    assert f"{len(scored)} of 6 scored, at least 4 needed" in core.reasons[-1]
    for d in DIMENSIONS:
        if d not in scored:
            assert d in core.reasons[-1]


def test_exactly_four_scored_gets_a_score_over_four_dimensions(
    build: Build, cfg: EngineConfig
) -> None:
    core = run_core(build(scores=only(("demand_pain", "feasibility", "risk", "learning"))), cfg)
    assert core.verdict != "INSUFFICIENT_EVIDENCE"
    assert core.score == 80.0  # four 4.0 scores: the renormalised weights add to 100
    assert any("covers 4 of 6" in r and "competition" in r for r in core.reasons)


def test_renormalised_weights_equal_the_plain_sum_when_all_six_are_scored(
    cfg: EngineConfig,
) -> None:
    weights = cfg.weights_for("startup")
    full = {d: 3.0 for d in DIMENSIONS}
    assert weighted_score(full, weights) == 60.0
    four = {d: 3.0 for d in DIMENSIONS if d not in ("risk", "learning")}
    assert weighted_score(four, weights) == pytest.approx(60.0)  # not 48: nothing counts as 0


@pytest.mark.parametrize("missing", REQUIRED)
def test_no_go_while_a_required_dimension_is_missing(
    build: Build, cfg: EngineConfig, missing: str
) -> None:
    scored = tuple(d for d in DIMENSIONS if d != missing)
    core = run_core(build(scores=only(scored)), cfg)  # five 4.0 scores: 80 and no floor breach
    assert core.score == 80.0
    assert core.verdict == "PIVOT"
    assert f"GO needs {missing} scored" in core.reasons[-1]
    assert core.reasons[-1].index(f"find out {missing}") < core.reasons[-1].index("weakest")


def test_only_learning_missing_can_still_be_go(build: Build, cfg: EngineConfig) -> None:
    core = run_core(build(scores=only(REQUIRED)), cfg)
    assert core.verdict == "GO" and core.score == 80.0


def test_a_floor_breach_among_the_scored_still_blocks_go(build: Build, cfg: EngineConfig) -> None:
    scores = only(REQUIRED, {**GOOD, "risk": 1.0})
    core = run_core(build(scores=scores), cfg)
    assert core.verdict == "PIVOT" and core.weakest == "risk"


def test_pivot_and_no_go_with_four_or_five_scores_are_allowed(
    build: Build, cfg: EngineConfig
) -> None:
    low = {d: 1.5 for d in DIMENSIONS}
    no_go = run_core(build(scores=only(REQUIRED, low)), cfg)
    assert no_go.verdict == "NO-GO"  # 30 < T_no 50
    mid = {d: 2.8 for d in DIMENSIONS}
    pivot = run_core(build(scores=only(REQUIRED[:4], mid)), cfg)
    assert pivot.verdict == "PIVOT" and pivot.score == 56.0


def test_confidence_is_taken_over_the_scored_dimensions_only(
    build: Build, cfg: EngineConfig
) -> None:
    only_dims = cfg.model_copy(
        update={"confidence": cfg.confidence.model_copy(update={"w_dims": 1.0, "w_sources": 0.0})}
    )
    conf = {d: 0.5 for d in DIMENSIONS}
    conf["learning"] = 0.0  # an unscored dimension has confidence 0; it must not drag the mean down
    core = run_core(build(scores=only(REQUIRED), conf=conf), only_dims)
    assert core.confidence == 0.5 and core.verdict == "GO"  # exactly the minimum passes
    below = run_core(build(scores=only(REQUIRED), conf={**conf, "risk": 0.4}), only_dims)
    assert below.verdict == "INSUFFICIENT_EVIDENCE" and "confidence" in below.reasons[-1]


def test_the_gates_still_win(build: Build, cfg: EngineConfig) -> None:
    thin = run_core(build(scores=only(REQUIRED), n_sources=2), cfg)
    assert thin.verdict == "INSUFFICIENT_EVIDENCE" and "evidence gate" in thin.reasons[-1]
    long = run_core(build(scores=only(REQUIRED), effort=10_000), cfg)
    assert long.verdict == "NO-GO" and "feasibility gate" in long.reasons[-1]


def test_every_pair_of_missing_dimensions_is_deterministic(build: Build, cfg: EngineConfig) -> None:
    for gone in combinations(DIMENSIONS, 2):
        scores = {d: (None if d in gone else 3.5) for d in DIMENSIONS}
        a, b = evaluate(build(scores=scores), cfg), evaluate(build(scores=scores), cfg)
        assert a == b and a.verdict != "INSUFFICIENT_EVIDENCE"
        assert a.verdict != "GO" or all(d not in gone for d in REQUIRED)


def test_sensitivity_never_invents_a_score_and_still_runs_14_times(
    build: Build, cfg: EngineConfig
) -> None:
    result = evaluate(build(scores=only((*REQUIRED[:4], "learning"))), cfg)
    assert result.sensitivity.runs == 14
    # perturbing the weight of the unscored dimension shifts the others in proportion, and the
    # renormalisation undoes it: no flip comes from it, and no crash
    assert all(
        "risk" not in f.change or f.change.startswith("score") for f in result.sensitivity.flips
    )
    assert result.adjusted_scores["risk"] is None


def test_what_if_never_proposes_a_score_for_an_unscored_dimension(
    build: Build, cfg: EngineConfig
) -> None:
    inp = build(scores=only((*REQUIRED[:4], "learning"), {**GOOD, "demand_pain": 3.0}))
    base = evaluate(inp, cfg)
    for candidate in suggest(inp, cfg, base):
        assert candidate.dimension != "risk"


def test_challenges_adjust_scored_dimensions_only(build: Build, cfg: EngineConfig) -> None:
    inp = build(
        scores=only(REQUIRED),
        objections=[
            {"dimension": "learning", "objection_id": "o1"},  # unscored: nothing to lower
            {"dimension": "risk", "objection_id": "o2"},
        ],
    )
    core = run_core(inp, cfg)
    assert core.adjusted_scores["learning"] is None
    assert core.adjusted_scores["risk"] == 3.5

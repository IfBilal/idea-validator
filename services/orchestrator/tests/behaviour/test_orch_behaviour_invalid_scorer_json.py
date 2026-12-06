"""Behaviour: a scorer answers with invalid JSON, or fails and recovers (docs/harness/14 section 3).

M9 and M10 retry and fall back inside their own module (docs/harness/12). What M3 owes is
this: a bad answer never becomes a score, the dimension abstains (score null, confidence 0),
the verdict still comes only from M11 and the run still ends with a card.
"""

from typing import Any

import pytest

from svc_orchestrator.models.state import RunStatus, ValidateState
from svc_orchestrator.testing import FakeWorld, Harness, fake_verdict

SCORE_ALL = ("validators", "POST /score-all")
VERDICT = ("verdict", "POST /verdict")
EFFORT = {"estimated_effort_hours": 50}  # the user supplies it, so no question interrupts the run


async def run(h: Harness) -> ValidateState:
    await h.start(overrides=EFFORT)
    return await h.state()


def sent_scores(world: FakeWorld) -> list[dict[str, Any]]:
    scores: list[dict[str, Any]] = world.bodies(*VERDICT)[0]["scores"]
    return scores


def assert_ended_with_m11_card(state: ValidateState, label: str) -> None:
    assert state.status is RunStatus.SUCCEEDED
    assert state.card is not None
    assert state.card["verdict"] == label  # M11's word, whatever the scorer did


async def test_garbage_200_body_makes_every_dimension_abstain_and_m11_still_decides() -> None:
    world = FakeWorld()
    world.faults[SCORE_ALL] = ["garbage"]
    world.verdict_fn = lambda req: fake_verdict(
        req, "INSUFFICIENT_EVIDENCE", score=None, confidence=0.0
    )
    h = Harness(world)
    state = await run(h)
    assert world.count(*SCORE_ALL) == 1  # a bad body is a module bug: not retried, not repaired
    scores = sent_scores(world)
    assert len(scores) == 6
    assert all(s["score"] is None and s["confidence"] == 0 for s in scores)
    assert all(s["evidence_ids"] == [] for s in scores)
    assert state.degraded is True
    assert state.card is not None and state.card["degraded"] is True
    assert_ended_with_m11_card(state, "INSUFFICIENT_EVIDENCE")
    assert world.cache == {}  # a degraded card is never cached
    assert "run_completed" in h.event_types()


async def test_the_card_verdict_is_what_m11_returned_not_what_the_scores_suggest() -> None:
    world = FakeWorld()
    world.faults[SCORE_ALL] = ["garbage"]
    world.label = "GO"  # the fake engine says GO even though every dimension abstained
    state = await run(Harness(world))
    assert all(s["score"] is None for s in sent_scores(world))
    assert_ended_with_m11_card(state, "GO")


async def test_one_malformed_dimension_abstains_and_the_valid_ones_survive() -> None:
    world = FakeWorld()

    def scorer(body: dict[str, Any]) -> Any:
        scores = world._scores(body)
        scores[1] = {"dimension": "competition", "score": "score: high"}  # not a number
        return {"scores": scores, "extra": world.extra}

    world.score_fn = scorer
    state = await run(Harness(world))
    by_dim = {s["dimension"]: s for s in sent_scores(world)}
    assert by_dim["competition"]["score"] is None
    assert by_dim["competition"]["confidence"] == 0
    assert by_dim["demand_pain"]["score"] == 3.5
    real = {e["evidence_id"] for e in world.evidence}
    assert by_dim["demand_pain"]["evidence_ids"]
    assert set(by_dim["demand_pain"]["evidence_ids"]) <= real
    assert_ended_with_m11_card(state, "GO")


@pytest.mark.parametrize(
    "fault", [502, 503]
)  # a timeout is not retried for scoring: it repeats minutes of work
async def test_a_retry_that_succeeds_gives_real_scores_and_a_clean_card(fault: int | str) -> None:
    world = FakeWorld()
    world.faults[SCORE_ALL] = [fault]
    h = Harness(world)
    state = await run(h)
    assert world.count(*SCORE_ALL) == 2
    assert all(s["score"] == 3.5 for s in sent_scores(world))
    assert state.degraded is False
    assert_ended_with_m11_card(state, "GO")
    record = next(r for r in h.records if r.tool == "m9.score_all")
    assert (record.retries, record.error) == (1, None)


async def test_a_persistent_failure_abstains_after_the_bounded_retries() -> None:
    world = FakeWorld()
    world.faults[SCORE_ALL] = [503] * 10
    h = Harness(world)
    state = await run(h)
    assert world.count(*SCORE_ALL) == 3  # one try and two retries, never more
    assert all(s["score"] is None and s["confidence"] == 0 for s in sent_scores(world))
    assert state.degraded is True
    assert_ended_with_m11_card(state, "GO")
    record = next(r for r in h.records if r.tool == "m9.score_all")
    assert record.error is not None


@pytest.mark.parametrize(
    ("max_retries", "failures", "calls", "abstains"),
    [
        (0, 1, 1, True),  # no retry allowed: one failure is final
        (1, 1, 2, False),  # one retry recovers one failure
        (1, 2, 2, True),  # ... but not two
        (2, 2, 3, False),  # the default: two retries recover two failures
        (2, 3, 3, True),  # ... and a third failure abstains, with no fourth attempt
    ],
)
async def test_retry_boundaries(
    max_retries: int, failures: int, calls: int, abstains: bool
) -> None:
    world = FakeWorld()
    # 503, not a timeout: a timeout is final for scoring (it repeats minutes of work), a 503 is retried
    world.faults[SCORE_ALL] = [503] * failures
    state = await run(Harness(world, max_retries=max_retries))
    assert world.count(*SCORE_ALL) == calls
    assert all((s["score"] is None) is abstains for s in sent_scores(world))
    assert state.card is not None
    assert state.card["degraded"] is abstains


async def test_scorer_errors_reported_by_m9_degrade_the_card_and_it_is_not_cached() -> None:
    """A model outage (M9 answers 200 with errored abstentions) is not a thin-evidence verdict."""
    world = FakeWorld()

    def scorer(body: dict[str, Any]) -> Any:
        scores = world._scores(body)
        scores[0] = {**scores[0], "score": None, "confidence": 0.0, "evidence_ids": []}
        errors = [{"scorer": "demand", "dimension": "demand_pain", "error": "RATE_LIMITED: 429"}]
        return {"scores": scores, "extra": world.extra, "errors": errors}

    world.score_fn = scorer
    state = await run(Harness(world))
    assert state.degraded is True
    assert state.card is not None and state.card["degraded"] is True
    assert any("scoring failed" in n and "demand_pain" in n for n in state.card["notes"])
    assert world.cache == {}


async def test_an_insufficient_card_says_why_each_dimension_has_no_score() -> None:
    world = FakeWorld()

    def scorer(body: dict[str, Any]) -> Any:
        scores = world._scores(body)
        scores[0] = {
            **scores[0],
            "score": None,
            "confidence": 0.0,
            "evidence_ids": [],
            "reason": "no evidence",
        }
        errors = [{"scorer": "x", "dimension": "competition", "error": "RATE_LIMITED"}]
        scores[1] = {**scores[1], "score": None, "confidence": 0.0, "evidence_ids": [],
                     "reason": "scorer error: RATE_LIMITED: 429"}  # fmt: skip
        return {"scores": scores, "extra": world.extra, "errors": errors}

    world.score_fn = scorer
    world.verdict_fn = lambda req: fake_verdict(
        req, "INSUFFICIENT_EVIDENCE", score=None, confidence=0.0
    )
    state = await run(Harness(world))
    card = state.card
    assert card is not None and card["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert card["abstention_causes"]["demand_pain"]["cause"] == "no_evidence"
    assert card["abstention_causes"]["competition"]["cause"] == "scoring_failed"
    assert any(
        m.startswith("competition") and "not a lack of evidence" in m for m in card["missing"]
    )
    assert "engine_reasons" in card


async def test_a_card_answered_by_a_fallback_model_is_not_cached_under_the_configured_key() -> None:
    world = FakeWorld()

    def scorer(body: dict[str, Any]) -> Any:
        scores = world._scores(body)
        scores[0] = {**scores[0], "model": "hosted-zai", "fallback": True}
        return {"scores": scores, "extra": world.extra}

    world.score_fn = scorer
    h = Harness(world)
    await h.start()
    state = await h.state()
    assert state.card is not None
    assert any("fallback model answered" in n for n in state.card["notes"])
    assert world.cache == {}  # a fallback answer is never served as the configured model's result
    control = FakeWorld()
    await Harness(control).start()
    assert len(control.cache) == 1  # a normal run is cached


async def test_a_failed_evidence_gate_keeps_its_reason_next_to_the_causes() -> None:
    world = FakeWorld()

    def scorer(body: dict[str, Any]) -> Any:
        scores = world._scores(body)
        scores[0] = {**scores[0], "score": None, "confidence": 0.0, "evidence_ids": [],
                     "reason": "no evidence"}  # fmt: skip
        return {"scores": scores, "extra": world.extra}

    world.score_fn = scorer

    def gate_failed(req: Any) -> Any:
        v = fake_verdict(req, "INSUFFICIENT_EVIDENCE", score=None, confidence=0.0)
        v["reasons"] = ["evidence gate: 2 of 3 independent sources, 1 of 2 platforms"]
        v["missing"] = ["1 more independent source(s)", "1 more platform(s)"]
        return v

    world.verdict_fn = gate_failed
    state = await run(Harness(world))
    card = state.card
    assert card is not None
    assert any("evidence gate: 2 of 3" in r for r in card["reasons"])  # the engine's reason stays
    assert "1 more independent source(s)" in card["missing"]
    assert any(m.startswith("demand pain") for m in card["missing"])  # and the cause is added


async def test_a_scorer_timeout_abstains_at_once_without_a_second_wait() -> None:
    world = FakeWorld()
    world.faults[SCORE_ALL] = ["timeout"] * 10
    h = Harness(world)
    state = await run(h)
    assert world.count(*SCORE_ALL) == 1
    assert all(s["score"] is None and s["confidence"] == 0 for s in sent_scores(world))
    assert state.degraded is True
    record = next(r for r in h.records if r.tool == "m9.score_all")
    assert record.retries == 0 and record.error is not None

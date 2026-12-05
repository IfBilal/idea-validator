"""Pure builders: evidence handling, score parsing, verdict requests, claims, unknowns."""

from datetime import UTC, date, datetime
from typing import Any

import pytest

from common.schemas import DimensionScore, EvidenceItem
from common.schemas.types import DIMENSIONS
from svc_orchestrator.models.api import EFFORT_CAP, UnknownSpec
from svc_orchestrator.services import builders

RUBRICS = {d: f"{d}@v1" for d in DIMENSIONS}
E1, E2, E3 = "card_8f21a0b1#c0", "card_8f21a0b1#c2", "card_77aa00bb#c1"


def evidence(eid: str, source: str = "hackernews") -> EvidenceItem:
    return EvidenceItem.model_validate(
        {
            "evidence_id": eid,
            "card_id": eid.split("#")[0],
            "quote": f"quote {eid}",
            "source": source,
            "url": "https://example.com/x",
            "retrieved_at": "2026-05-01T00:00:00Z",
        }
    )


def raw_score(dim: str, score: float | None = 3.0, ids: list[str] | None = None) -> dict[str, Any]:
    return {
        "dimension": dim,
        "score": score,
        "confidence": 0.8 if score is not None else 0,
        "evidence_ids": [E1] if ids is None else ids,
        "reason": "because",
        "rubric_version": f"{dim}@v1",
        "model": "m10",
    }


def full_raw() -> list[dict[str, Any]]:
    return [raw_score(d) for d in DIMENSIONS]


# ---- queries and evidence ------------------------------------------------------------------
def test_one_query_per_purpose_and_the_core_phrase_is_short() -> None:
    idea = (
        "A command-line tool that exports Notion and Obsidian notes to clean, portable Markdown "
        "with working links and images, because built-in exports are slow and lose structure."
    )
    queries = builders.evidence_queries(idea)
    assert len(queries) == len(set(queries)) == 7
    lowered = [q.lower() for q in queries]
    assert any("competitor" in q or "alternative" in q for q in lowered)
    assert any("complain" in q or "frustrat" in q for q in lowered)
    assert any("demand" in q or "looking for" in q for q in lowered)
    assert any("technology" in q or "libraries" in q for q in lowered)  # feasibility, learning
    assert (
        queries[-1] != queries[1]
    )  # a risk query of its own (policy pages only, see evidence_plan)
    assert any(q.startswith("problem: ") and "because" in q for q in queries)  # the full sentence
    core = builders.core_phrase(idea)
    assert core in queries  # the bare core is a query of its own
    assert core.startswith("A command-line tool that exports Notion") and "because" not in core
    assert "slow and lose structure" not in core


def test_core_phrase_cuts_the_rationale_and_long_text_at_a_word() -> None:
    assert builders.core_phrase("A to-do app, since people forget tasks.") == "A to-do app"
    assert builders.core_phrase("Plain idea with no reason") == "Plain idea with no reason"
    long = builders.core_phrase("word " * 100)
    assert len(long) <= builders.CORE_CHARS and not long.endswith(" ")


@pytest.mark.parametrize(
    "idea",
    [
        "A tool which turns lecture recordings into revision quizzes",
        "An app that shows students which courses clash while they plan a timetable",
        "A site that works as a shared calendar for flatmates",
    ],
)
def test_ordinary_grammar_is_not_cut_as_a_rationale(idea: str) -> None:
    assert builders.core_phrase(idea) == idea


def test_a_core_of_fewer_than_three_words_falls_back_to_the_whole_sentence() -> None:
    assert builders.core_phrase("Todo app because I forget") == "Todo app because I forget"


def test_long_ideas_are_truncated_in_queries() -> None:
    queries = builders.evidence_queries("x" * 4000)
    assert all(len(q) <= 340 for q in queries)


def test_merge_takes_rank_one_of_every_query_before_rank_two_of_any() -> None:
    a, b, c = (evidence(E1), evidence(E2), evidence(E3))
    merged = builders.merge_evidence([[a, b], [c]])
    assert [e.evidence_id for e in merged] == [E1, E3, E2]  # so a cap keeps every purpose


def test_merge_evidence_dedupes_by_id_keeping_first_occurrence_order() -> None:
    merged = builders.merge_evidence([[evidence(E1), evidence(E2)], [evidence(E2), evidence(E3)]])
    assert [e.evidence_id for e in merged] == [E1, E2, E3]


def test_merge_evidence_of_nothing_is_empty() -> None:
    assert builders.merge_evidence([[], []]) == []


@pytest.mark.parametrize(
    ("items", "sources", "platforms"),
    [
        ([], 0, 0),
        ([evidence(E1)], 1, 1),
        ([evidence(E1), evidence(E2)], 1, 1),  # two chunks of one card are one source
        ([evidence(E1), evidence(E3, "github")], 2, 2),
        ([evidence(E1), evidence(E3)], 2, 1),
    ],
)
def test_evidence_stats_count_distinct_cards_and_platforms(
    items: list[EvidenceItem], sources: int, platforms: int
) -> None:
    assert builders.evidence_stats(items) == (sources, platforms)


@pytest.mark.parametrize(
    ("sources", "platforms", "thin"),
    [(3, 2, False), (2, 2, True), (3, 1, True), (0, 0, True), (10, 5, False)],
)
def test_thin_evidence_boundaries(sources: int, platforms: int, thin: bool) -> None:
    assert builders.is_thin(sources, platforms) is thin


# ---- parsing scores: evidence or abstain ---------------------------------------------------
def by_dim(scores: list[DimensionScore]) -> dict[str, DimensionScore]:
    return {s.dimension: s for s in scores}


def test_a_full_valid_response_yields_six_scores_in_canonical_order() -> None:
    scores = builders.parse_scores(full_raw()[::-1], {E1}, RUBRICS)
    assert [s.dimension for s in scores] == list(DIMENSIONS)
    assert all(s.score == 3.0 for s in scores)


def test_missing_dimension_becomes_an_abstention() -> None:
    raw = [r for r in full_raw() if r["dimension"] != "risk"]
    risk = by_dim(builders.parse_scores(raw, {E1}, RUBRICS))["risk"]
    assert risk.score is None
    assert risk.confidence == 0
    assert risk.evidence_ids == []
    assert risk.abstained is True
    assert risk.rubric_version == "risk@v1"


def test_invalid_scorer_json_items_abstain_only_that_dimension() -> None:
    raw: list[Any] = full_raw()
    raw[1] = "not an object"
    raw[2] = {"dimension": "differentiation", "score": 99, "confidence": 2}
    got = by_dim(builders.parse_scores(raw, {E1}, RUBRICS))
    assert got["competition"].score is None
    assert got["differentiation"].score is None
    assert got["demand_pain"].score == 3.0


def test_unknown_dimension_names_are_ignored() -> None:
    raw = [*full_raw(), {**raw_score("demand_pain"), "dimension": "vibes"}]
    assert len(builders.parse_scores(raw, {E1}, RUBRICS)) == 6


def test_duplicate_dimension_keeps_the_first_valid_one() -> None:
    first = {**raw_score("risk"), "score": 1.0}
    second = {**raw_score("risk"), "score": 5.0}
    got = by_dim(builders.parse_scores([first, second], {E1}, RUBRICS))
    assert got["risk"].score == 1.0


def test_evidence_ids_not_handed_to_the_scorer_are_dropped() -> None:
    raw = [raw_score("risk", ids=[E1, "card_deadbeef#c9"])]
    risk = by_dim(builders.parse_scores(raw, {E1}, RUBRICS))["risk"]
    assert risk.evidence_ids == [E1]
    assert risk.score == 3.0


def test_a_score_whose_evidence_is_all_invented_abstains() -> None:
    raw = [raw_score("risk", ids=["card_deadbeef#c9"])]
    risk = by_dim(builders.parse_scores(raw, {E1}, RUBRICS))["risk"]
    assert risk.score is None
    assert risk.evidence_ids == []


def test_a_non_null_score_with_no_evidence_abstains() -> None:
    raw = [raw_score("risk", ids=[])]
    assert by_dim(builders.parse_scores(raw, {E1}, RUBRICS))["risk"].score is None


def test_a_scorer_abstention_is_kept_as_an_abstention() -> None:
    raw = [raw_score("risk", score=None, ids=[])]
    risk = by_dim(builders.parse_scores(raw, {E1}, RUBRICS))["risk"]
    assert risk.score is None
    assert risk.abstained is True


@pytest.mark.parametrize("score", [0.0, 5.0])
def test_score_boundaries_are_accepted(score: float) -> None:
    got = by_dim(builders.parse_scores([raw_score("risk", score=score)], {E1}, RUBRICS))
    assert got["risk"].score == score


@pytest.mark.parametrize("score", [-0.1, 5.1])
def test_scores_outside_zero_to_five_abstain(score: float) -> None:
    got = by_dim(builders.parse_scores([raw_score("risk", score=score)], {E1}, RUBRICS))
    assert got["risk"].score is None


def test_abstain_all_gives_six_abstentions() -> None:
    scores = builders.abstain_all(RUBRICS, "scorer unavailable")
    assert [s.dimension for s in scores] == list(DIMENSIONS)
    assert all(s.score is None and s.abstained for s in scores)
    assert "scorer unavailable" in scores[0].reason


def test_abstain_reason_is_capped_to_the_schema_limit() -> None:
    assert len(builders.abstain_all(RUBRICS, "x" * 2000)[0].reason) <= 600


def test_rubric_version_falls_back_when_m11_did_not_list_one() -> None:
    assert builders.abstain_all({}, "r")[0].rubric_version == "demand_pain@v1"


# ---- gate inputs, answers and the verdict request ------------------------------------------
PROFILE = {"goal": "startup", "hours_per_week": 10, "weeks_available": 12, "team_size": 2}


def request(**kw: Any) -> dict[str, Any]:
    scores = builders.parse_scores(full_raw(), {E1}, RUBRICS)
    args: dict[str, Any] = {
        "idea_id": "idea_1",
        "version": 2,
        "run_id": "run_1",
        "profile": PROFILE,
        "scores": scores,
        "n_sources": 4,
        "n_platforms": 2,
        "extra": {"estimated_effort_hours": 100, "risk_blocker": None, "duplicate_of": None},
        "overrides": {},
        "answers": {},
        "objections": [],
    }
    return builders.build_verdict_request(**{**args, **kw})


def test_verdict_request_has_the_m11_shape() -> None:
    body = request()
    assert set(body) == {
        "idea_id",
        "version",
        "run_id",
        "profile",
        "scores",
        "gate_inputs",
        "objections_accepted",
    }
    assert body["profile"] == PROFILE
    assert body["gate_inputs"] == {
        "n_sources": 4,
        "n_platforms": 2,
        "estimated_effort_hours": 100,
        "risk_blocker": None,
        "duplicate_of": None,
    }
    assert [s["dimension"] for s in body["scores"]] == list(DIMENSIONS)
    assert body["scores"][0]["score"] == 3.0


def test_abstained_scores_are_sent_as_explicit_nulls() -> None:
    scores = builders.abstain_all(RUBRICS, "x")
    body = request(scores=scores)
    assert body["scores"][0]["score"] is None
    assert body["scores"][0]["confidence"] == 0


def test_user_overrides_beat_the_scorer_estimate_and_answers_beat_both() -> None:
    assert (
        request(overrides={"estimated_effort_hours": 60})["gate_inputs"]["estimated_effort_hours"]
        == 60
    )
    both = request(
        overrides={"estimated_effort_hours": 60}, answers={"estimated_effort_hours": 200.0}
    )
    assert both["gate_inputs"]["estimated_effort_hours"] == 200.0


def test_an_unanswered_question_leaves_the_estimate_untouched() -> None:
    body = request(answers={"estimated_effort_hours": None})
    assert body["gate_inputs"]["estimated_effort_hours"] == 100


def test_profile_answers_change_the_profile_block() -> None:
    body = request(answers={"hours_per_week": 25.0})
    assert body["profile"]["hours_per_week"] == 25.0


def test_answers_never_replace_a_score() -> None:
    body = request(answers={"competition": 4.5})
    assert {s["dimension"]: s["score"] for s in body["scores"]}["competition"] == 3.0


def test_missing_effort_is_never_fabricated() -> None:
    with pytest.raises(ValueError, match="estimated_effort_hours"):
        request(extra={})
    assert builders.effort_is_unknown({}, {}, {}) is True
    assert builders.effort_is_unknown({"estimated_effort_hours": 5}, {}, {}) is False
    assert builders.effort_is_unknown({}, {"estimated_effort_hours": 5}, {}) is False
    assert builders.effort_is_unknown({}, {}, {"estimated_effort_hours": 5.0}) is False
    assert builders.effort_is_unknown({}, {}, {"estimated_effort_hours": None}) is True


@pytest.mark.parametrize(
    "bad", ["lots", -5, -0.1, True, float("nan"), float("inf"), EFFORT_CAP + 1, None, []]
)
def test_unusable_scorer_effort_counts_as_unknown(bad: Any) -> None:
    assert builders.effort_is_unknown({"estimated_effort_hours": bad}, {}, {}) is True


@pytest.mark.parametrize("ok", [0, 0.0, 1, EFFORT_CAP])
def test_boundary_scorer_effort_is_known(ok: float) -> None:
    assert builders.effort_is_unknown({"estimated_effort_hours": ok}, {}, {}) is False
    body = request(extra={"estimated_effort_hours": ok})
    assert body["gate_inputs"]["estimated_effort_hours"] == ok


def test_extra_with_wrong_types_is_ignored_not_trusted() -> None:
    body = request(extra={"estimated_effort_hours": 7, "risk_blocker": 5, "duplicate_of": []})
    assert body["gate_inputs"]["risk_blocker"] is None
    assert body["gate_inputs"]["duplicate_of"] is None


def test_risk_blocker_and_duplicate_are_forwarded_as_strings() -> None:
    body = request(
        extra={
            "estimated_effort_hours": 1,
            "risk_blocker": "needs a licence",
            "duplicate_of": "card_1",
        }
    )
    assert body["gate_inputs"]["risk_blocker"] == "needs a licence"
    assert body["gate_inputs"]["duplicate_of"] == "card_1"


def test_objections_are_forwarded() -> None:
    body = request(objections=[{"dimension": "competition", "objection_id": "o1"}])
    assert body["objections_accepted"] == [{"dimension": "competition", "objection_id": "o1"}]


def test_profile_for_verdict_picks_only_the_four_fields_m11_needs() -> None:
    full = {
        "user_id": "u",
        "skills": ["x"],
        "hours_per_week": 8,
        "weeks_available": 10,
        "team_size": 3,
        "compute": "laptop",
        "goal": "portfolio",
        "interests": [],
        "version": 4,
    }
    assert builders.profile_for_verdict(full) == {
        "goal": "portfolio",
        "hours_per_week": 8,
        "weeks_available": 10,
        "team_size": 3,
    }


# ---- unknowns and questions ----------------------------------------------------------------
def test_default_unknown_is_effort_with_a_half_to_double_range() -> None:
    unknowns = builders.pending_unknowns({"estimated_effort_hours": 100}, {}, [], [])
    assert len(unknowns) == 1
    spec = unknowns[0]
    assert (spec.scope, spec.field, spec.range) == (
        "gate_input",
        "estimated_effort_hours",
        (50, 200),
    )


def test_no_default_unknown_when_effort_is_known_from_the_user() -> None:
    assert (
        builders.pending_unknowns(
            {"estimated_effort_hours": 100}, {"estimated_effort_hours": 40}, [], []
        )
        == []
    )


def test_no_default_unknown_when_the_scorer_gave_no_estimate() -> None:
    assert builders.pending_unknowns({}, {}, [], []) == []


def test_caller_declared_unknowns_come_after_the_default_and_skip_overridden_ones() -> None:
    custom = UnknownSpec(
        scope="profile", field="hours_per_week", range=(5, 20), question="How many hours?"
    )
    covered = UnknownSpec(scope="profile", field="team_size", range=(1, 9))
    got = builders.pending_unknowns(
        {"estimated_effort_hours": 100},
        {"team_size": 3},
        [custom.model_dump(), covered.model_dump()],
        [],
    )
    assert [u.field for u in got] == ["estimated_effort_hours", "hours_per_week"]


def test_already_asked_unknowns_are_not_asked_again() -> None:
    got = builders.pending_unknowns(
        {"estimated_effort_hours": 100}, {}, [], ["estimated_effort_hours"]
    )
    assert got == []


def test_at_most_three_questions_are_ever_asked() -> None:
    assert builders.MAX_QUESTIONS == 3
    specs = [UnknownSpec(scope="profile", field="team_size", range=(1, 4)).model_dump()]
    asked = ["a", "b", "c"]
    assert builders.pending_unknowns({"estimated_effort_hours": 100}, {}, specs, asked) == []


def test_unknown_spec_validates_scope_field_and_range() -> None:
    with pytest.raises(ValueError):
        UnknownSpec(scope="gate_input", field="vibes", range=(1, 2))
    with pytest.raises(ValueError):
        UnknownSpec(scope="profile", field="team_size", range=(5, 1))


@pytest.mark.parametrize(
    ("scope", "field"),
    [("score", "risk"), ("gate_input", "n_sources"), ("gate_input", "n_platforms")],
)
def test_scores_and_evidence_facts_are_not_unknowns(scope: str, field: str) -> None:
    with pytest.raises(ValueError):
        UnknownSpec(scope=scope, field=field, range=(0, 1))


@pytest.mark.parametrize(
    ("scope", "field", "low", "high"),
    [
        ("profile", "hours_per_week", 0, 80),
        ("profile", "weeks_available", 1, 52),
        ("profile", "team_size", 1, 10),
        ("gate_input", "estimated_effort_hours", 0, EFFORT_CAP),
    ],
)
def test_unknown_ranges_must_lie_within_the_field_bounds(
    scope: str, field: str, low: float, high: float
) -> None:
    UnknownSpec(scope=scope, field=field, range=(low, high))
    with pytest.raises(ValueError):
        UnknownSpec(scope=scope, field=field, range=(low - 1, high))
    with pytest.raises(ValueError):
        UnknownSpec(scope=scope, field=field, range=(low, high + 1))
    with pytest.raises(ValueError):
        UnknownSpec(scope=scope, field=field, range=(low, float("nan")))


def test_effort_question_is_mandatory_text_with_the_full_range() -> None:
    q = builders.effort_question()
    assert q["question_id"] == "q_estimated_effort_hours"
    assert q["field"] == "estimated_effort_hours"
    assert q["range"] == [0, EFFORT_CAP]
    assert q["required"] is True
    assert "verdict" in q["why_it_matters"]


def test_voi_request_wraps_the_verdict_request_range_and_unknown() -> None:
    spec = UnknownSpec(scope="gate_input", field="estimated_effort_hours", range=(50, 200))
    body = builders.voi_request(request(), spec)
    assert body["unknown"] == {"scope": "gate_input", "field": "estimated_effort_hours"}
    assert body["range"] == [50, 200]
    assert body["input"]["idea_id"] == "idea_1"


def test_question_payload_names_what_changes() -> None:
    spec = UnknownSpec(scope="gate_input", field="estimated_effort_hours", range=(50, 200))
    q = builders.question_payload(spec, low=("GO", 50), high=("NO-GO", 200))
    assert q["question_id"] == "q_estimated_effort_hours"
    assert q["field"] == "estimated_effort_hours"
    assert "GO" in q["why_it_matters"] and "NO-GO" in q["why_it_matters"]
    assert q["text"]


def test_custom_question_text_is_used() -> None:
    spec = UnknownSpec(
        scope="profile", field="team_size", range=(1, 4), question="How big is your team?"
    )
    q = builders.question_payload(spec, low=("GO", 1), high=("PIVOT", 4))
    assert q["text"] == "How big is your team?"


# ---- claims --------------------------------------------------------------------------------
def test_claims_exist_only_for_scores_with_evidence() -> None:
    scores = builders.parse_scores(full_raw()[:3], {E1}, RUBRICS)
    claims = builders.build_claims(scores)
    assert [c["claim_id"] for c in claims] == [
        "cl_demand_pain",
        "cl_competition",
        "cl_differentiation",
    ]
    assert claims[0]["evidence_ids"] == [E1]
    assert claims[0]["dimension"] == "demand_pain"
    assert claims[0]["text"] == "because"


def test_a_claim_text_is_never_empty() -> None:
    score = DimensionScore.model_validate({**raw_score("risk"), "reason": ""})
    assert builders.build_claims([score])[0]["text"] == "risk score 3.0"


def test_unsupported_claims_make_their_dimension_abstain() -> None:
    scores = builders.parse_scores(full_raw(), {E1}, RUBRICS)
    results = [{"claim_id": f"cl_{d}", "supported": d != "risk", "reason": "x"} for d in DIMENSIONS]
    new, removed = builders.apply_claim_results(scores, results)
    assert removed == ["cl_risk"]
    got = by_dim(new)
    assert got["risk"].score is None
    assert got["risk"].evidence_ids == []
    assert got["risk"].abstained is True
    assert got["demand_pain"].score == 3.0


def test_a_claim_with_no_result_is_treated_as_unsupported() -> None:
    scores = builders.parse_scores(full_raw(), {E1}, RUBRICS)
    results = [{"claim_id": f"cl_{d}", "supported": True, "reason": "ok"} for d in DIMENSIONS[1:]]
    _, removed = builders.apply_claim_results(scores, results)
    assert removed == ["cl_demand_pain"]


def test_all_supported_changes_nothing() -> None:
    scores = builders.parse_scores(full_raw(), {E1}, RUBRICS)
    results = [{"claim_id": f"cl_{d}", "supported": True, "reason": "ok"} for d in DIMENSIONS]
    new, removed = builders.apply_claim_results(scores, results)
    assert removed == []
    assert new == scores


def test_results_for_claims_we_never_sent_are_ignored() -> None:
    scores = builders.parse_scores(full_raw(), {E1}, RUBRICS)
    results = [{"claim_id": f"cl_{d}", "supported": True, "reason": "ok"} for d in DIMENSIONS]
    results.append({"claim_id": "cl_ghost", "supported": False, "reason": "x"})
    assert builders.apply_claim_results(scores, results)[1] == []


def test_already_abstained_dimensions_have_no_claim_to_remove() -> None:
    scores = builders.abstain_all(RUBRICS, "x")
    new, removed = builders.apply_claim_results(scores, [])
    assert removed == []
    assert new == scores


def test_replay_record_keeps_numbers_and_ids_and_copies_the_verdict_summary() -> None:
    request = {
        "idea_id": "i",
        "version": 2,
        "run_id": "r",
        "profile": {"goal": "startup"},
        "scores": [
            {
                "dimension": "risk",
                "score": 3.0,
                "confidence": 0.5,
                "evidence_ids": ["card_aaaaaaaa#c0"],
                "reason": "secret idea text",
                "features": {"x": 1},
            }
        ],
        "gate_inputs": {"n_sources": 5},
    }
    verdict = {"verdict": "GO", "stability": "STABLE", "score": 71.0, "confidence": 0.8, "extra": 1}
    engine_input, summary = builders.replay_record(request, verdict)
    assert engine_input["scores"] == [
        {"dimension": "risk", "score": 3.0, "confidence": 0.5, "evidence_ids": ["card_aaaaaaaa#c0"]}
    ]
    assert engine_input["objections_accepted"] == []
    assert summary["verdict"] == "GO"
    assert "extra" not in summary


def test_replay_record_traces_gate_text_as_short_tokens_only() -> None:
    long_text = "my startup idea about dentists " * 20
    request = {
        "scores": [],
        "gate_inputs": {
            "n_sources": 5,
            "n_platforms": 2,
            "estimated_effort_hours": 100.0,
            "risk_blocker": long_text,
            "duplicate_of": "acme-invoices",
        },
    }
    engine_input, _ = builders.replay_record(request, {})
    gates = engine_input["gate_inputs"]
    assert "dentists" not in str(engine_input)
    assert gates["risk_blocker"]  # still truthy: the risk gate fires in replay
    assert len(gates["risk_blocker"]) <= 128
    assert gates["duplicate_of"] == "acme-invoices"  # a short token is kept
    assert gates["n_sources"] == 5
    assert gates["estimated_effort_hours"] == 100.0


def test_replay_record_keeps_absent_gate_text_absent() -> None:
    request = {"gate_inputs": {"n_sources": 1, "risk_blocker": None, "duplicate_of": ""}}
    gates = builders.replay_record(request, {})[0]["gate_inputs"]
    assert not gates["risk_blocker"]
    assert not gates["duplicate_of"]


def test_scorer_evidence_carries_name_source_and_month_and_validates_as_a_score_evidence() -> None:
    from common.schemas import ScoreEvidence

    item = evidence(E1, "github").model_copy(
        update={"card_name": "xwmx/nb", "published_at": date(2016, 1, 12)}
    )
    [sent] = builders.scorer_evidence([item])
    assert sent == {
        "evidence_id": E1,
        "quote": f"quote {E1}",
        "card_name": "xwmx/nb",
        "source": "github",
        "published": "2016-01",
    }
    ScoreEvidence.model_validate(sent)  # the wire shape is the schema's
    [bare] = builders.scorer_evidence([evidence(E1)])
    assert bare["card_name"] is None and bare["published"] is None


def test_a_very_long_card_name_is_cut_so_the_scorer_request_stays_valid() -> None:
    from common.schemas import ScoreEvidence

    item = evidence(E1).model_copy(update={"card_name": "n" * 5000})
    [sent] = builders.scorer_evidence([item])
    assert len(sent["card_name"] or "") == 200
    ScoreEvidence.model_validate(sent)


# ---- #274 / PDF U10: say why a dimension has no score ----------------------------------------
def test_each_cause_of_a_missing_score_is_named_for_what_it_is() -> None:
    scores: list[dict[str, Any]] = [
        {"dimension": "demand_pain", "score": None, "reason": "no evidence"},
        {
            "dimension": "competition",
            "score": None,
            "reason": "abstained: claim not supported by its evidence",
        },
        {"dimension": "risk", "score": None, "reason": "scorer error: RATE_LIMITED: 429"},
        {"dimension": "learning", "score": 3.0, "reason": "ok"},
    ]
    results: list[dict[str, Any]] = [
        {"claim_id": "cl_competition", "reason": "quote does not support"}
    ]
    causes = builders.abstention_causes(scores, results)
    assert set(causes) == {"demand_pain", "competition", "risk"}  # a scored dimension is not listed
    assert causes["demand_pain"]["cause"] == "no_evidence"
    assert causes["competition"] == {"cause": "claim_removed", "detail": "quote does not support"}
    assert causes["risk"]["cause"] == "scoring_failed"
    reasons, missing = builders.explain_abstentions(causes)
    assert len(missing) == 3 and any(
        "run it again later" in m and m.startswith("risk") for m in missing
    )
    assert any("removed" in m and "quote does not support" in m for m in missing)
    assert not any("missing" in m.lower() and "evidence for" in m for m in missing)
    assert len(reasons) == 3


def test_the_engines_gate_and_confidence_lines_survive_next_to_the_causes() -> None:
    assert builders.engine_lines(
        ["evidence gate: 2 of 3 independent sources", "abstained (no evidence): risk"],
        "abstained (no evidence)",
    ) == ["evidence gate: 2 of 3 independent sources"]
    assert builders.engine_lines(
        ["2 more independent source(s)", "evidence for risk"], "evidence for "
    ) == ["2 more independent source(s)"]
    assert builders.engine_lines(None, "x") == []


# ---- structured claims (scorer@v4, plan v3) ------------------------------------------------
def _structured_score(dimension: str = "demand_pain") -> DimensionScore:
    return DimensionScore.model_validate(
        {
            **raw_score(dimension),
            "reason": "One source, a clear pain. [model 3.0, prior 4.0, alpha 0.6]",
            "assessment": "One source, a clear pain.",
            "facts": [{"evidence_id": E1, "quote": "Notes export is slow and breaks."}],
        }
    )


def test_a_score_with_facts_is_sent_as_a_structured_claim() -> None:
    profile = {"hours_per_week": 10, "weeks_available": 12, "team_size": 2}
    features = {"estimated_effort_hours": 75, "risk_flags": [], "compute_fit": True}
    (claim,) = builders.build_claims(
        [_structured_score()], idea="A study planner", features=features, profile=profile
    )
    assert claim["text"] == "One source, a clear pain."  # the assessment, not the annotated reason
    assert claim["facts"] == [{"evidence_id": E1, "quote": "Notes export is slow and breaks."}]
    assert claim["idea"] == "A study planner"
    assert {75.0, 10.0, 12.0, 2.0, 120.0} <= set(claim["known_numbers"])  # 120 h in total
    assert True not in claim["known_numbers"]  # booleans are not numbers


def test_a_plain_score_is_still_sent_the_old_way() -> None:
    scores = builders.parse_scores(full_raw()[:1], {E1}, RUBRICS)
    (claim,) = builders.build_claims(scores, idea="x", features={"a": 1}, profile={})
    assert set(claim) == {"claim_id", "text", "evidence_ids", "dimension"}


def test_facts_citing_cards_the_run_does_not_have_are_dropped_on_parse() -> None:
    raw = {
        **raw_score("demand_pain"),
        "evidence_ids": [E1],
        "facts": [
            {"evidence_id": E1, "quote": "Notes export is slow and breaks."},
            {"evidence_id": "card_ffffffff#c0", "quote": "Not in this run at all."},
        ],
        "assessment": "ok",
    }
    (score, *_) = builders.parse_scores([raw], {E1}, RUBRICS)
    assert [f.evidence_id for f in score.facts or []] == [E1]


def test_known_numbers_ignore_text_and_cap_the_list() -> None:
    nums = builders.known_numbers({"a": "text", "b": [1, 2, {"c": 3.5}], "d": True}, None)
    assert nums == [1.0, 2.0, 3.5]
    assert len(builders.known_numbers({str(i): i for i in range(200)}, None)) == 64


def test_a_structured_score_counts_only_the_cards_of_its_facts_as_citations() -> None:
    # evidence_ids lists E1 and E3 but the only fact quotes E1: E3 was never checked, so it is dropped
    raw = {
        **raw_score("demand_pain"),
        "evidence_ids": [E1, E3],
        "facts": [{"evidence_id": E1, "quote": "Notes export is slow and breaks."}],
        "assessment": "ok",
    }
    (score, *_) = builders.parse_scores([raw], {E1, E3}, RUBRICS)
    assert score.evidence_ids == [E1]
    # a fact citing a card the score does not list does not count either; none left means abstain
    only_extra = {**raw, "evidence_ids": [E3]}
    (abstained, *_) = builders.parse_scores([only_extra], {E1, E3}, RUBRICS)
    assert abstained.score is None


def test_the_engine_input_carries_no_quotes_or_assessment() -> None:
    score = _structured_score()
    assert score.facts and score.assessment  # the score has them ...
    request = builders.build_verdict_request(
        idea_id="idea_1",
        version=1,
        run_id="run_1",
        profile={"goal": "portfolio", "hours_per_week": 10, "weeks_available": 12, "team_size": 1},
        scores=[score],
        n_sources=3,
        n_platforms=2,
        extra={"estimated_effort_hours": 40},
        overrides={},
        answers={},
        objections=[],
    )
    (sent,) = request["scores"]
    assert "facts" not in sent and "assessment" not in sent  # ... M11 never sees them


def _ev(eid: str, card: str, rank: int, **extra: object) -> dict[str, object]:
    return {
        "evidence_id": eid,
        "card_id": card,
        "rank": rank,
        "quote": "q " + eid,
        "source": "hackernews",
        "url": f"https://example.org/{eid}",
        "card_name": card,
        "published_at": "2026-11-23",
        **extra,
    }


def test_related_items_skip_cited_cap_at_ten_and_two_per_card() -> None:
    evidence = [_ev(f"c{n // 3}#c{n % 3}", f"c{n // 3}", n) for n in range(40)]
    out = builders.related_items(evidence, {"c0#c0"})
    assert len(out) == 10
    assert all(o["quote"] != "q c0#c0" for o in out)
    names = [o["card_name"] for o in out]
    assert max(names.count(n) for n in set(names)) <= 2
    assert out[0]["month"] == "2026-11" and out[0]["platform"] == "hackernews"


def test_related_items_cut_long_quotes_and_tolerate_missing_fields() -> None:
    out = builders.related_items(
        [_ev("a#c0", "a", 1, quote="x" * 900), {"evidence_id": "b#c0", "rank": 2}], set()
    )
    assert len(out[0]["quote"] or "") == builders.RELATED_QUOTE_CHARS
    assert out[1] == {
        "card_name": None,
        "platform": None,
        "month": None,
        "quote": None,
        "url": None,
    }


def test_related_items_unescape_html_entities_of_stack_exchange_titles() -> None:
    out = builders.related_items(
        [_ev("a#c0", "a", 1, card_name="It&#39;s a &quot;gap&quot;", quote="a &amp; b")], set()
    )
    assert out[0]["card_name"] == 'It\'s a "gap"' and out[0]["quote"] == "a & b"


def test_the_risk_query_reads_policy_pages_only_and_the_others_never_do() -> None:
    plan = builders.evidence_plan("A web app for a school to track student fee payments.")
    assert len(plan) == 7
    *market, risk = plan
    assert risk[1] == ("policy",) and "student" in risk[0]
    assert all("policy" not in sources for _, sources in market)
    assert builders.evidence_queries("x") == [q for q, _ in builders.evidence_plan("x")]


def test_policy_pages_do_not_count_as_market_sources_for_the_evidence_gate() -> None:
    def item(card: str, source: str) -> EvidenceItem:
        return EvidenceItem(
            evidence_id=f"{card}#c0",
            card_id=card,
            quote="q",
            source=source,
            url="https://example.com/x",
            retrieved_at=datetime(2026, 12, 5, tzinfo=UTC),
        )

    items = [item("card_00000001", "hackernews"), item("card_00000002", "policy")]
    assert builders.evidence_stats(items) == (1, 1)


def test_the_risk_query_names_the_kinds_of_data_the_idea_touches() -> None:
    health = builders.evidence_plan("A diabetes meal log app that stores blood sugar readings.")[
        -1
    ][0]
    assert health.startswith("health information") and "diabetes" in health
    money = builders.risk_topics("A web app for a school to track student tuition fee payments.")
    assert "payments and financial data" in money and "children and student records" in money
    assert builders.risk_topics("Zzz") == ""
    assert builders.evidence_plan("Zzz")[-1][0].startswith("terms of service")

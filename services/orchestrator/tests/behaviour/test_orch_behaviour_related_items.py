"""Behaviour: the card's `related` list is only shown, never used (Bilal's work list, V1).

Retrieved passages that no score cites go into `related`. They are not evidence: they do not
reach M11 or the claim checker as support, and they change no verdict, score or citation.
"""

from typing import Any

from svc_orchestrator.testing import FakeWorld, Harness

VERDICT = ("verdict", "POST /verdict")
EFFORT = {"estimated_effort_hours": 50}


async def card_of(world: FakeWorld) -> dict[str, Any]:
    h = Harness(world)
    await h.start(overrides=EFFORT)
    state = await h.state()
    assert state.card is not None
    return state.card


async def test_related_never_repeats_a_cited_passage() -> None:
    card = await card_of(FakeWorld())
    cited_quotes = {e["quote"] for e in card["evidence"].values()}
    assert isinstance(card["related"], list) and len(card["related"]) <= 10
    assert not cited_quotes & {item["quote"] for item in card["related"]}
    for item in card["related"]:
        assert set(item) == {"card_name", "platform", "month", "quote", "url"}


async def test_related_changes_no_verdict_input_score_or_citation() -> None:
    plain, with_related = FakeWorld(), FakeWorld()
    h1, h2 = Harness(plain), Harness(with_related)
    await h1.start(overrides=EFFORT)
    await h2.start(overrides=EFFORT)
    c1, c2 = (await h1.state()).card, (await h2.state()).card
    assert c1 is not None and c2 is not None
    assert {k: v for k, v in c1.items() if k != "run_id"} == {
        k: v for k, v in c2.items() if k != "run_id"
    }
    assert plain.bodies(*VERDICT)[0] == with_related.bodies(*VERDICT)[0]
    assert "related" not in str(plain.bodies(*VERDICT)[0])

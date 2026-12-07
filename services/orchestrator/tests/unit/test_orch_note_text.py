from common.errors import UpstreamError
from svc_orchestrator.services.validate_nodes import _why


def test_a_note_never_shows_an_internal_service_address() -> None:
    err = UpstreamError("http://ideation:8000 returned HTTP 502")
    assert _why(err) == "an internal service returned HTTP 502"


def test_text_without_an_address_is_unchanged() -> None:
    assert _why(UpstreamError("the model provider is rate limiting us")) == (
        "the model provider is rate limiting us"
    )


def test_the_question_explains_itself_in_words_not_field_names() -> None:
    from svc_orchestrator.models.api import UnknownSpec
    from svc_orchestrator.services.builders import question_payload

    spec = UnknownSpec(
        field="estimated_effort_hours", scope="gate_input", range=(0, 10000), question="How many?"
    )
    q = question_payload(spec, low=("PIVOT", 100.0), high=("NO-GO", 400.0))
    assert "your build time (in hours)" in q["why_it_matters"]
    assert "estimated_effort_hours" not in q["why_it_matters"]


def test_a_rate_limit_is_said_in_words() -> None:
    err = UpstreamError("http://critic:8000 returned HTTP 429")
    assert "rate limit" in _why(err) and "429" not in _why(err)

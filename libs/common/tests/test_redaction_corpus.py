import time

import pytest

from common.redaction import REDACTED, redact, scrub_pii
from common.testing import PII_NEGATIVE, PII_POSITIVE, REDACTION_NEGATIVE, REDACTION_POSITIVE


@pytest.mark.parametrize(("text", "secret"), REDACTION_POSITIVE)
def test_secret_shapes_are_redacted_in_free_text(text: str, secret: str) -> None:
    out = redact(text)
    assert secret not in out
    assert REDACTED in out


@pytest.mark.parametrize("text", REDACTION_NEGATIVE)
def test_ordinary_text_is_left_alone(text: str) -> None:
    assert redact(text) == text
    assert scrub_pii(text) == text


def test_pii_is_scrubbed() -> None:
    out = scrub_pii("mail bob@example.com or call +92 300 1234567 now")
    assert "bob@example.com" not in out
    assert "1234567" not in out


ADVERSARIAL = [
    "a" * 100_000,
    "a." * 50_000,
    "1-" * 50_000,
    "1" * 100_000,
    "@" * 100_000,
    "Bearer " * 20_000,
    "eyJ" * 40_000,
    "a@" * 50_000,
    "://" + "a:" * 50_000,
]


@pytest.mark.parametrize("text", ADVERSARIAL, ids=lambda t: f"{t[:6]}x{len(t)}")
def test_redaction_is_linear_on_adversarial_strings(text: str) -> None:
    # CPU time of this process, not wall clock: a loaded machine slows the wall clock (0.75 s was seen
    # in the full suite) but a quadratic scan would still burn seconds of CPU
    started = time.process_time()
    redact(text)
    scrub_pii(text)
    # 0.5 s failed 4 of 5 runs under load (the audit measured 0.37 to 0.57 s of CPU for the 120k-char
    # case); a quadratic scan of 100k characters takes minutes, so 3 s still proves linearity
    assert time.process_time() - started < 3.0


@pytest.mark.parametrize("text", PII_NEGATIVE)
def test_ids_dates_and_numbers_survive_pii_scrubbing(text: str) -> None:
    assert scrub_pii(text) == text
    assert redact(text) == text


@pytest.mark.parametrize(("text", "gone"), PII_POSITIVE)
def test_real_phone_and_email_shapes_are_still_masked(text: str, gone: str) -> None:
    out = scrub_pii(text)
    assert gone not in out
    assert out.startswith(text.split(gone)[0][:5])


def test_a_uuid_inside_a_sentence_is_untouched() -> None:
    text = "run 12345678-1234-4abc-8def-0123456789ab finished, owner 20261128-123456"
    assert scrub_pii(text) == text


@pytest.mark.parametrize(
    "key", ["cookie", "Set-Cookie", "authorization", "api_key", "password", "secret", "token"]
)
def test_every_sensitive_key_is_redacted(key: str) -> None:
    """A hand mutation of the audit (dropping `cookie` from the key pattern) passed 435 tests."""
    out = redact({key: "hunter2-value", "plain": "visible"})
    assert "hunter2-value" not in str(out)
    assert out["plain"] == "visible"

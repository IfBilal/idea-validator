from pydantic import Field

from .base import Message
from .types import Dimension, EvidenceId


class Fact(Message):
    """One thing a card says: a passage copied word for word from the cited card (plan v3)."""

    evidence_id: EvidenceId
    quote: str = Field(min_length=1, max_length=400)


class Claim(Message):
    claim_id: str
    text: str = Field(max_length=600)
    evidence_ids: list[EvidenceId]
    dimension: Dimension | None = None
    # Structured claim (scorer@v4): ``text`` is the assessment, ``facts`` the verbatim quotes.
    # A claim without facts is checked the old way. ``idea`` lets the relevance judge ask
    # "about THIS idea?"; ``known_numbers`` are the numbers of the features and profile.
    facts: list[Fact] | None = Field(default=None, max_length=8)
    idea: str | None = Field(default=None, max_length=4000)
    known_numbers: list[float] | None = Field(default=None, max_length=64)


class ClaimCheckRequest(Message):
    run_id: str = Field(min_length=1, max_length=64, pattern=r"\S")
    claims: list[Claim]


class FactResult(Message):
    evidence_id: EvidenceId
    ok: bool
    reason: str  # "ok" or why this quote was not accepted


class ClaimResult(Message):
    claim_id: str
    supported: bool
    reason: str
    supporting_quote: str | None = None
    checked_evidence_ids: list[str] | None = None
    fact_results: list[FactResult] | None = None


class ClaimCheckResponse(Message):
    results: list[ClaimResult]

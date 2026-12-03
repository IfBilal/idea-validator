from pydantic import Field

from .base import Message
from .types import Dimension, EvidenceId


class Claim(Message):
    claim_id: str
    text: str = Field(max_length=600)
    evidence_ids: list[EvidenceId]
    dimension: Dimension | None = None


class ClaimCheckRequest(Message):
    run_id: str = Field(min_length=1, max_length=64, pattern=r"\S")
    claims: list[Claim]
    # the student's idea: names in it may be mentioned as the idea itself (never as a competitor)
    idea_text: str | None = Field(default=None, max_length=4000)


class ClaimResult(Message):
    claim_id: str
    supported: bool
    reason: str
    supporting_quote: str | None = None
    checked_evidence_ids: list[str] | None = None


class ClaimCheckResponse(Message):
    results: list[ClaimResult]

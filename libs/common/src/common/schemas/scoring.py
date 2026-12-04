from typing import Annotated, Any

from pydantic import Field, StringConstraints

from .base import Message
from .claims import Fact
from .profile import StudentProfile
from .types import Dimension, EvidenceId, RubricVersion, Source

# M10 answers this (score None, fallback True) when the model gave no usable JSON twice; M9 turns it
# into a scorer error, not an abstention, so the run is degraded and never cached (issue #259)
INVALID_OUTPUT_REASON = "model output invalid after retry"


class DimensionScore(Message):
    """M9/M10 output. ``score=None`` means the scorer abstained (no valid evidence)."""

    dimension: Dimension
    score: Annotated[float, Field(ge=0, le=5)] | None
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[EvidenceId]
    features: dict[str, Any] | None = None
    reason: str = Field(max_length=600)
    rubric_version: RubricVersion
    model: str
    abstained: bool | None = None
    adjusted_by_challenge: float | None = None
    fallback: bool | None = None
    # scorer@v4: ``facts`` are passages copied word for word from the cited cards, ``assessment``
    # is the scorer's own judgement; ``reason`` repeats the assessment for older readers.
    facts: list[Fact] | None = Field(default=None, max_length=8)
    assessment: str | None = Field(default=None, max_length=600)


class ScoreEvidence(Message):
    """One cited passage. The metadata lets a scorer tell sources, products and dates apart."""

    evidence_id: EvidenceId
    quote: str
    card_name: str | None = Field(default=None, max_length=200)
    source: Source | None = None
    published: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")  # year and month


class ScoreRequest(Message):
    rubric_id: Annotated[str, StringConstraints(pattern=r"^[a-z_]+@v\d+$")]
    idea: str = Field(max_length=4000)
    profile: StudentProfile | None = None
    evidence: list[ScoreEvidence]
    features: dict[str, Any]
    run_id: str
    # set only on the one repeat of a score M12 rejected: why it was rejected (plan v3, step 4)
    repair: str | None = Field(default=None, max_length=300)

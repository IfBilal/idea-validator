"""Why a dimension has no score: a bucket for every abstained dimension of a card (issue #270).

The card keeps the reason text of each dimension; this groups it so a run can say how many
abstentions were the model's own 'no evidence', how many the claim checker removed, and how many
were a scoring failure (which is an outage, never a result).
"""

from collections.abc import Mapping
from typing import Any

SCORING_FAILED = "scoring_failed"
CLAIM_REMOVED = "claim_removed"
INVALID_EVIDENCE_IDS = "invalid_evidence_ids"
NO_EVIDENCE = "model_or_gate_no_evidence"


def why_abstained(score: Mapping[str, Any]) -> str:
    reason = str(score.get("reason", ""))
    if reason.startswith(("scorer error", "abstained: scorers unavailable")):
        return SCORING_FAILED
    if "claim not supported" in reason:
        return CLAIM_REMOVED
    if "no valid evidence" in reason:
        return INVALID_EVIDENCE_IDS
    if "no evidence" in reason:
        return NO_EVIDENCE
    return "other"


def abstention_reasons(card: Mapping[str, Any]) -> dict[str, str]:
    """dimension -> bucket, for every dimension of the card that has no numeric score."""
    scores = card.get("scores")
    if not isinstance(scores, list):
        return {}
    return {
        str(s["dimension"]): why_abstained(s)
        for s in scores
        if isinstance(s, dict) and s.get("score") is None and "dimension" in s
    }

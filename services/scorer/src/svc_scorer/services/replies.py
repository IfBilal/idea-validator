"""Validate the model's JSON reply. Pure functions: no I/O, no framework.

Unknown keys (for example a stray ``verdict``) are dropped, never propagated: the verdict is
computed only by M11 (CLAUDE.md rule 1).
"""

import html
import json
import math
import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

REASON_MAX = 600
_FENCE = re.compile(r"^```[a-zA-Z0-9]*\s*(.*?)\s*```$", re.DOTALL)


class ReplyError(ValueError):
    """The model reply is not a valid score object."""


@dataclass(frozen=True)
class ParsedReply:
    score: float | None
    confidence: float
    evidence_ids: list[str]
    reason: str
    # scorer@v4: passages copied from cited cards, and the scorer's own judgement (``reason`` is
    # then a copy of the assessment); both empty for the older reply shape
    facts: tuple[tuple[str, str], ...] = ()
    assessment: str | None = None


def _reject_constant(name: str) -> Any:
    raise ReplyError(f"non-finite number {name} in reply")


def _number(value: Any, field: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ReplyError(f"{field} must be a number")
    if not math.isfinite(value) or not low <= value <= high:
        raise ReplyError(f"{field} must be within [{low}, {high}]")
    return float(value)


def parse_reply(text: str) -> ParsedReply:
    stripped = text.strip()
    if fenced := _FENCE.match(stripped):
        stripped = fenced.group(1)
    if not stripped:
        raise ReplyError("empty reply")
    try:
        body = json.loads(stripped, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise ReplyError("reply is not valid JSON") from exc
    if not isinstance(body, dict):
        raise ReplyError("reply must be a JSON object")
    if "facts" in body:
        return _parse_structured(body)
    for key in ("score", "confidence", "evidence_ids", "reason"):
        if key not in body:
            raise ReplyError(f"missing field {key}")

    score = None if body["score"] is None else _number(body["score"], "score", 0, 5)
    confidence = _number(body["confidence"], "confidence", 0, 1)
    ids = body["evidence_ids"]
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ReplyError("evidence_ids must be a list of strings")
    reason = body["reason"]
    if not isinstance(reason, str):
        raise ReplyError("reason must be a string")
    return ParsedReply(
        score=score,
        confidence=0.0 if score is None else confidence,
        evidence_ids=list(dict.fromkeys(ids)),
        reason=reason[:REASON_MAX],
    )


MAX_FACTS = 8


def _parse_structured(body: dict[str, Any]) -> ParsedReply:
    for key in ("score", "confidence", "facts", "assessment"):
        if key not in body:
            raise ReplyError(f"missing field {key}")
    score = None if body["score"] is None else _number(body["score"], "score", 0, 5)
    confidence = _number(body["confidence"], "confidence", 0, 1)
    raw = body["facts"]
    if not isinstance(raw, list):
        raise ReplyError("facts must be a list")
    facts: list[tuple[str, str]] = []
    for item in raw[:MAX_FACTS]:
        if not isinstance(item, dict):
            raise ReplyError("each fact must be an object")
        evidence_id, quote = item.get("evidence_id"), item.get("quote")
        if not isinstance(evidence_id, str) or not isinstance(quote, str):
            raise ReplyError("a fact needs an evidence_id and a quote, both strings")
        # the prompt shows passages HTML-escaped; a model that copies "&amp;" copied the text
        cleaned = html.unescape(quote).strip()
        if cleaned:
            facts.append((evidence_id, cleaned[:400]))
    assessment = body["assessment"]
    if not isinstance(assessment, str):
        raise ReplyError("assessment must be a string")
    return ParsedReply(
        score=score,
        confidence=0.0 if score is None else confidence,
        evidence_ids=list(dict.fromkeys(e for e, _ in facts)),
        reason=assessment[:REASON_MAX],
        facts=tuple(facts),
        assessment=assessment[:REASON_MAX],
    )


def resolve_evidence(cited: list[str], provided: Collection[str]) -> list[str]:
    """Keep only ids that were in the request (CLAUDE.md rule 2); order preserved."""
    return [i for i in cited if i in provided]

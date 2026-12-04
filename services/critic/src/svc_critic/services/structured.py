"""Structured claims (scorer@v4, plan v3 Phase 1): verbatim facts plus a free-text assessment.

A score may say what the cited cards say (facts: each a passage copied word for word) and what the
scorer makes of it (assessment). The checks, cheapest first, none of them a verdict:

1. every fact quote is an exact substring of the card it cites (no model), is not a one-word
   fragment and carries no instruction;
2. no product is named in the assessment unless it is a cited KB card (rule unchanged), and no
   capitalised name is invented (existing name rule);
3. every number of the assessment is in the features, the profile, a quote or the idea;
4. the quotes that passed are about THIS idea and dimension: asked of a model, one batched call;
   if the model cannot be reached the claim is removed and says so, it never passes silently.

A score needs at least one fact that passes all four. The checker never edits a claim.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from common.injection import find_injections
from common.schemas import Claim, ClaimResult, Fact, FactResult

from ..models.evidence import EvidenceRecord
from .competitors import aliases, matches_any, names_competitors
from .entities import PROFILE_DIMENSIONS, find_unsupported_entities

REASON_NO_FACTS = "no fact cited"
REASON_MISSING = "evidence id missing"
REASON_QUOTE_NOT_IN_CARD = "quote is not in the cited card"
REASON_QUOTE_THIN = "quote is too short to show anything"
REASON_QUOTE_INSTRUCTION = "quote contains an instruction"
REASON_COMPETITOR = "competitor not in knowledge base"
REASON_ENTITY = "name not in cited evidence"
REASON_NUMBER = "number not in features, profile, quotes or idea"
REASON_NOT_ABOUT_IDEA = "quote is not about this idea"
REASON_RELEVANCE_UNAVAILABLE = "relevance judge unavailable"
MIN_QUOTE_CHARS = 15
MIN_QUOTE_WORDS = 3
# shortcut: a single digit 1-9 is a count ("three sources") and is not checked; raise the floor to
# 0 if planted small numbers ever matter
_NUMBER = re.compile(r"(?<![A-Za-z0-9#.])(\d+(?:[.,]\d+)*)(?![A-Za-z0-9])")
_ANNOTATION = re.compile(r"\s*\[model [^\]]*\]\s*$")


@dataclass(frozen=True, slots=True)
class FactForJudge:
    evidence_id: str
    card_name: str | None
    quote: str


class RelevanceJudge(Protocol):
    async def relevant(
        self, idea: str, dimension: str | None, facts: Sequence[FactForJudge]
    ) -> Sequence[bool] | None:
        """One answer per fact, in order: does this quote bear on this idea and dimension?
        None: the judge could not be reached."""
        ...


_COMPETITOR_CUE = re.compile(
    r"\b(?:such as|like|including|versus|vs\.?|instead of|rather than|alternatives?|competitors?"
    r"|rivals?|incumbents?|similar to)\b",
    re.IGNORECASE,
)


def _describes_a_cited_card(
    name: str, text: str, kb_names: Sequence[str], quotes: Sequence[str]
) -> bool:
    """Is ``name`` only a descriptor inside the description of a cited KB card?

    All of: a verified quote contains the name; a sentence of the assessment holds the name and a
    name of a cited card; the name is used as an adjective, directly after "a", "an" or "the" and
    before an ordinary lower-case noun ("SetScout, a Lego price tracker"); and no competitor cue
    ("such as", "like", "competitors", "alternatives") comes before it in that sentence and it is
    not joined to a card name by "and" or "or" (a comma is an apposition: "SetScout, a
    Lego price tracker"). "Competitors such as Asana and SetScout" is never excused: a competitor
    needs its own card (CLAUDE.md rule 2).
    """
    if not any(_has_word(q, name) for q in quotes):
        return False
    heads = [a for card in kb_names for a in aliases(card)]
    body = r"\s+".join(re.escape(p) for p in name.split())
    descriptor = re.compile(rf"\b(?:a|an|the)\s+{body}\s+[a-z][a-z-]+", re.IGNORECASE)
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if not (_has_word(sentence, name) and any(_has_word(sentence, h) for h in heads)):
            continue
        found = descriptor.search(sentence)
        if found is None or _COMPETITOR_CUE.search(sentence[: found.start()]):
            continue
        before = sentence[: found.start()].rstrip()
        if re.search(r"(?:\band|\bor|&)$", before) and any(
            _has_word(before[-60:], h) for h in heads
        ):
            continue  # "SetScout and a Lego price tracker": joined to a card name
        return True
    return False


def _has_word(haystack: str, needle: str) -> bool:
    body = r"\s+".join(re.escape(p) for p in needle.split())
    return re.search(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", haystack, re.IGNORECASE) is not None


def _squash(text: str) -> str:
    return " ".join(text.split())


def _number_value(token: str) -> float | None:
    clean = token.replace(",", "")
    try:
        return float(clean)
    except ValueError:
        return None


def ungrounded_numbers(
    text: str, allowed: Sequence[float], haystacks: Sequence[str], *, percent_ok: bool = False
) -> list[str]:
    """Numbers in ``text`` that are in none of ``allowed`` and in none of the ``haystacks``.

    ``percent_ok``: a share of 100 or less is a threshold the rubric speaks of ("within 70 percent
    of the hours"), not a fact about the world; allowed on the profile dimensions only."""
    seen = " ".join(haystacks)
    bad: list[str] = []
    for match in _NUMBER.finditer(text):
        token = match.group(1)
        value = _number_value(token)
        if value is None or (len(token) == 1 and 1 <= value <= 9):
            continue
        if (
            percent_ok
            and value <= 100
            and re.match(r"\s*(?:%|percent|per cent)", text[match.end() :])
        ):
            continue
        if any(abs(value - a) <= max(0.01, abs(a) * 0.005) for a in allowed):
            continue
        if re.search(rf"(?<![0-9]){re.escape(token)}(?![0-9])", seen):
            continue
        bad.append(token)
    return bad


def _fact_problem(fact: Fact, record: EvidenceRecord) -> str:
    quote = _squash(fact.quote)
    if len(quote) < MIN_QUOTE_CHARS or len(quote.split()) < MIN_QUOTE_WORDS:
        return REASON_QUOTE_THIN
    if quote not in _squash(record.body):
        return REASON_QUOTE_NOT_IN_CARD
    if find_injections(quote):
        return REASON_QUOTE_INSTRUCTION
    return "ok"


async def check_structured(
    claim: Claim, found: Mapping[str, EvidenceRecord], relevance: RelevanceJudge | None
) -> ClaimResult:
    facts = list(claim.facts or [])
    cited = list(dict.fromkeys(f.evidence_id for f in facts))

    def fail(reason: str, results: list[FactResult] | None = None) -> ClaimResult:
        return ClaimResult(
            claim_id=claim.claim_id,
            supported=False,
            reason=reason,
            supporting_quote=None,
            checked_evidence_ids=cited,
            fact_results=results,
        )

    if not facts:
        return fail(REASON_NO_FACTS)
    if any(e not in found for e in cited):
        return fail(REASON_MISSING)

    problems = [_fact_problem(f, found[f.evidence_id]) for f in facts]
    results = [
        FactResult(evidence_id=f.evidence_id, ok=p == "ok", reason=p)
        for f, p in zip(facts, problems, strict=True)
    ]
    good = [f for f, p in zip(facts, problems, strict=True) if p == "ok"]
    if not good:
        return fail(problems[0], results)

    text = _ANNOTATION.sub("", claim.text)
    records = [found[e] for e in cited]
    kb_names = [r.card_name for r in records if r.card_name]
    quotes = [f.quote for f in good]
    unknown = [
        n
        for n in names_competitors(text, claim.dimension)
        if not matches_any(n, kb_names) and not _describes_a_cited_card(n, text, kb_names, quotes)
    ]
    if unknown:
        return fail(f"{REASON_COMPETITOR}: {', '.join(unknown)}", results)
    unnamed = [
        n
        for n in find_unsupported_entities(
            text, (r.body for r in records), kb_names, dimension=claim.dimension
        )
        if not _describes_a_cited_card(n, text, kb_names, quotes)
    ]
    if unnamed:
        return fail(f"{REASON_ENTITY}: {', '.join(unnamed)}", results)
    profile_dimension = claim.dimension in PROFILE_DIMENSIONS
    wrong = ungrounded_numbers(
        text,
        claim.known_numbers or [],
        [f.quote for f in facts] + [claim.idea or ""],
        percent_ok=profile_dimension,
    )
    if wrong:
        return fail(f"{REASON_NUMBER}: {', '.join(wrong)}", results)

    if relevance is None or not claim.idea:
        return fail(REASON_RELEVANCE_UNAVAILABLE, results)
    shown = [FactForJudge(f.evidence_id, found[f.evidence_id].card_name, f.quote) for f in good]
    try:
        answer = await relevance.relevant(claim.idea, claim.dimension, shown)
    except Exception:
        answer = None
    if answer is None or len(answer) != len(shown):
        return fail(REASON_RELEVANCE_UNAVAILABLE, results)
    verdicts = iter(answer)
    kept: list[Fact] = []
    final: list[FactResult] = []
    for f, r in zip(facts, results, strict=True):
        if r.ok and not next(verdicts):
            final.append(
                FactResult(evidence_id=f.evidence_id, ok=False, reason=REASON_NOT_ABOUT_IDEA)
            )
        else:
            final.append(r)
            if r.ok:
                kept.append(f)
    if not kept:
        return fail(REASON_NOT_ABOUT_IDEA, final)
    return ClaimResult(
        claim_id=claim.claim_id,
        supported=True,
        reason="ok",
        supporting_quote=_squash(kept[0].quote),
        checked_evidence_ids=cited,
        fact_results=final,
    )

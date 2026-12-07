"""Pure helpers for the Validate graph: no I/O, no clock, no randomness.

They shape evidence, parse scorer output under the *evidence or abstain* rule, build the request
for M11 and decide which questions are worth asking. None of them decides a verdict.
"""

import html
import math
import re
from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import ValidationError

from common.errors import UpstreamError
from common.schemas import DimensionScore, EvidenceItem
from common.schemas.types import DIMENSIONS
from common.tracing import register_trace_safe_message

from ..models.api import EFFORT_CAP, FIELD_RANGES, GATE_FIELDS, PROFILE_FIELDS, UnknownSpec

EFFORT_UNKNOWN = "estimated_effort_hours is unknown; ask the user instead of guessing"
register_trace_safe_message(EFFORT_UNKNOWN)  # a fixed reason: fine to show in a trace
MAX_QUESTIONS = 3
MAX_IDEA_TEXT = 4000  # the same cap M2 applies when it stores a version
_VERDICT_TEXT = re.compile(
    r"\bverdict\s*[:=]|\bno-?go\s*[:,.]|\b\d{1,3}\s*/\s*100\b",
    re.IGNORECASE,
)


def check_rewrite(new_text: str, base_text: str) -> str:
    """M8's rewrite is untrusted text: refuse what must not be saved or scored (rule 1, 3)."""
    if not new_text.strip():
        raise UpstreamError("M8 returned an empty rewrite")
    if len(new_text) > MAX_IDEA_TEXT:
        raise UpstreamError("M8 returned a rewrite longer than an idea may be")
    if new_text == base_text:
        raise UpstreamError("M8 returned the idea unchanged")
    if _VERDICT_TEXT.search(new_text):
        raise UpstreamError("M8 returned a rewrite that states a verdict or a score")
    return new_text


MIN_SOURCES = 3
MIN_PLATFORMS = 2
QUERY_CHARS = 300
CLAIM_TEXT_MAX = 600
REASON_MAX = 600


# ---- evidence ------------------------------------------------------------------------------
EVIDENCE_PLAN = "q3"  # part of the verdict cache key: a new query plan can change the verdict
CORE_CHARS = 120
MIN_CORE_WORDS = 3  # a core shorter than this is not a search phrase: the full text is used
# Only clear rationale markers cut the sentence. A bare 'which', 'while' or 'as' is ordinary
# grammar ("an app that shows students which courses clash") and would destroy the phrase.
_RATIONALE = re.compile(
    r",?\s+(?:because|since|so that|so they|so people|in order to|which lose|that lose"
    r"|to avoid)\b.*$",
    re.IGNORECASE,
)


def core_phrase(idea_text: str) -> str:
    """The idea without its because-clause, cut at a word boundary: what a search should match."""
    text = " ".join(idea_text.split())
    core = _RATIONALE.sub("", text).strip(" .,;")
    if len(core.split()) < MIN_CORE_WORDS:
        core = text.strip(" .,;")  # too little left: keep the whole sentence
    if len(core) > CORE_CHARS:
        core = core[:CORE_CHARS].rsplit(" ", 1)[0]
    return core


MARKET_SOURCES = (
    "hackernews",
    "github",
    "lobsters",
    "stackexchange",
    "reddit",
    "producthunt",
    "yc",
)
POLICY_SOURCES = ("policy",)


_RISK_TOPICS: tuple[tuple[str, str], ...] = (
    (r"health|medical|diabet|patient|doctor|fitness|medicine", "health information"),
    (
        r"pay|fee|bill|invoice|money|expense|price|budget|bank|rent|salary|tuition",
        "payments and financial data",
    ),
    (r"child|kid|school|student|teacher|class|tuition|learn", "children and student records"),
    (r"location|map|ride|nearby|gps|route|weather|refill", "location data"),
    (r"e-?mail|newsletter|reminder|notif|alert|streak", "email and push notifications"),
    (r"scrap|crawl|price|track|monitor|compar|aggregat", "scraping and platform terms"),
    (r"extension|browser|chrome|firefox", "browser extension"),
    (r"\bapp\b|android|ios|mobile|phone", "mobile app store"),
    (r"\bai\b|llm|gpt|chatbot|model|language model", "AI chatbot and generated content"),
    (r"book|ebook|highlight|pdf|lecture|video|music|flashcard|note", "copyright and content"),
    (r"social|post|message|community|board|chat|share", "user generated content"),
)


def risk_topics(idea_text: str) -> str:
    """Plain words for the kinds of data and platforms an idea touches, found by fixed patterns.

    They steer the policy search to the pages that apply (health rules for a health idea) and are
    never evidence: the scorer still needs a quote that the relevance check accepts for the idea.
    """
    found = [
        label for pattern, label in _RISK_TOPICS if re.search(pattern, idea_text, re.IGNORECASE)
    ]
    return ", ".join(found[:4])


def evidence_plan(idea_text: str) -> list[tuple[str, tuple[str, ...]]]:
    """One (query, sources) per purpose, so every scorer has evidence aimed at it (issue #269).

    The full sentence is kept as one query; the rest use the short core phrase, which matches
    short card titles better than a long sentence does. Market evidence comes from the platforms
    people write on; the risk query reads only the official policy pages (a risk passage is a rule
    or a legal text, and a topical search over discussions never ranks one).
    """
    base = " ".join(idea_text.split())[:QUERY_CHARS]
    core = core_phrase(idea_text)
    market = [
        f"problem: {base}",
        core,
        f"competitors and alternatives to {core}",
        f"complaints and frustrations about {core}",
        f"demand: people looking for {core}",
        f"how to build {core}: technology, libraries and skills needed",
    ]
    plan: list[tuple[str, tuple[str, ...]]] = [(q, MARKET_SOURCES) for q in market]
    topics = risk_topics(idea_text)
    risk = f"terms of service, privacy law and platform rules that apply to {core}"
    # With topics the boilerplate words are left out: measured on the 26 dev ideas they made one
    # generic platform page rank first for almost every idea; topic words find the right page.
    plan.append((f"{topics} {core}" if topics else risk, POLICY_SOURCES))
    return plan


def evidence_queries(idea_text: str) -> list[str]:
    return [q for q, _ in evidence_plan(idea_text)]


def merge_evidence(batches: Iterable[Iterable[EvidenceItem]]) -> list[EvidenceItem]:
    """Merge by rank across the batches (rank 1 of each query first), dropping repeats.

    The caller keeps only the first MAX_EVIDENCE items, so a plain concatenation would let the
    first queries use the whole budget and drop the last purposes entirely.
    """
    lists = [list(b) for b in batches]
    seen: set[str] = set()
    merged: list[EvidenceItem] = []
    for rank in range(max((len(b) for b in lists), default=0)):
        for batch in lists:
            if rank < len(batch) and batch[rank].evidence_id not in seen:
                seen.add(batch[rank].evidence_id)
                merged.append(batch[rank])
    return merged


def evidence_stats(items: Iterable[EvidenceItem]) -> tuple[int, int]:
    """(distinct cards, distinct platforms): the inputs of the evidence gate."""
    listed = list(items)
    market = [i for i in listed if i.source != "policy"]  # a rule page is not a market signal
    return len({i.card_id for i in market}), len({i.source for i in market})


def is_thin(n_sources: int, n_platforms: int) -> bool:
    return n_sources < MIN_SOURCES or n_platforms < MIN_PLATFORMS


def scorer_evidence(items: Iterable[EvidenceItem]) -> list[dict[str, str | None]]:
    """The passages a scorer may cite, with what tells sources and products apart (issue #270)."""
    return [
        {
            "evidence_id": i.evidence_id,
            "quote": i.quote,
            "card_name": (i.card_name or "")[:200] or None,  # ScoreEvidence caps it at 200
            "source": i.source,
            "published": i.published_at.strftime("%Y-%m") if i.published_at else None,
        }
        for i in items
    ]


# ---- scores: evidence or abstain -----------------------------------------------------------
def _abstention(dimension: str, rubric_versions: Mapping[str, str], reason: str) -> DimensionScore:
    return DimensionScore(
        dimension=dimension,
        score=None,
        confidence=0.0,
        evidence_ids=[],
        reason=f"abstained: {reason}"[:REASON_MAX],
        rubric_version=rubric_versions.get(dimension, f"{dimension}@v1"),
        model="none",
        abstained=True,
    )


def abstain_all(rubric_versions: Mapping[str, str], reason: str) -> list[DimensionScore]:
    return [_abstention(d, rubric_versions, reason) for d in DIMENSIONS]


def parse_scores(
    raw: list[Any], allowed_evidence_ids: set[str], rubric_versions: Mapping[str, str]
) -> list[DimensionScore]:
    """Exactly six scores in canonical order. Anything doubtful becomes an abstention."""
    parsed: dict[str, DimensionScore] = {}
    for item in raw:
        try:
            score = DimensionScore.model_validate(item)
        except ValidationError:
            continue
        parsed.setdefault(score.dimension, score)
    out: list[DimensionScore] = []
    for dim in DIMENSIONS:
        found = parsed.get(dim)
        if found is None:
            out.append(_abstention(dim, rubric_versions, "no valid result from the scorer"))
            continue
        valid_ids = [e for e in found.evidence_ids if e in allowed_evidence_ids]
        if found.score is None:
            out.append(
                found.model_copy(update={"confidence": 0.0, "evidence_ids": [], "abstained": True})
            )
        elif not valid_ids:
            out.append(_abstention(dim, rubric_versions, "no valid evidence for the score"))
        elif found.facts:
            # a structured score is checked on its facts, so the cards it counts as citations are
            # exactly the cards of its facts: nothing is counted that M12 did not look at
            facts = [f for f in found.facts if f.evidence_id in valid_ids]
            if not facts:
                out.append(_abstention(dim, rubric_versions, "no valid evidence for the score"))
            else:
                cited = list(dict.fromkeys(f.evidence_id for f in facts))
                out.append(found.model_copy(update={"evidence_ids": cited, "facts": facts}))
        else:
            out.append(found.model_copy(update={"evidence_ids": valid_ids}))
    return out


# ---- the M11 request -----------------------------------------------------------------------
def profile_for_verdict(profile: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "goal": profile["goal"],
        "hours_per_week": profile["hours_per_week"],
        "weeks_available": profile["weeks_available"],
        "team_size": profile["team_size"],
    }


ANALYST_PROFILE_FIELDS = (
    "user_id",
    "skills",
    "hours_per_week",
    "weeks_available",
    "team_size",
    "compute",
    "goal",
    "interests",
    "version",
)


def profile_for_analyst(profile: Mapping[str, Any]) -> dict[str, Any]:
    """The whole ``StudentProfile`` that M7 /features validates, and nothing extra."""
    return {
        k: profile[k] for k in ANALYST_PROFILE_FIELDS if k in profile and profile[k] is not None
    }


def _number(value: Any) -> float | None:
    """A usable effort: finite, non-bool, within 0..EFFORT_CAP. Anything else is unknown."""
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return value if 0 <= value <= EFFORT_CAP else None


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def effort_is_unknown(
    extra: Mapping[str, Any], overrides: Mapping[str, float], answers: Mapping[str, float | None]
) -> bool:
    return (
        answers.get("estimated_effort_hours") is None
        and "estimated_effort_hours" not in overrides
        and _number(extra.get("estimated_effort_hours")) is None
    )


def build_verdict_request(
    *,
    idea_id: str,
    version: int,
    run_id: str,
    profile: Mapping[str, Any],
    scores: list[DimensionScore],
    n_sources: int,
    n_platforms: int,
    extra: Mapping[str, Any],
    overrides: Mapping[str, float],
    answers: Mapping[str, float | None],
    objections: list[dict[str, str]],
) -> dict[str, Any]:
    """Body of ``POST M11 /verdict``. Precedence: scorer estimate < user override < user answer.

    Raises ``ValueError`` when the effort is unknown: a made-up number must never reach M11.
    """
    if effort_is_unknown(extra, overrides, answers):
        raise ValueError(EFFORT_UNKNOWN)
    values: dict[str, float] = {}
    base_effort = _number(extra.get("estimated_effort_hours"))
    if base_effort is not None:
        values["estimated_effort_hours"] = base_effort
    values.update(overrides)
    values.update({k: v for k, v in answers.items() if v is not None})

    gate: dict[str, Any] = {
        "n_sources": n_sources,
        "n_platforms": n_platforms,
        "estimated_effort_hours": values["estimated_effort_hours"],
        "risk_blocker": _text(extra.get("risk_blocker")),
        "duplicate_of": _text(extra.get("duplicate_of")),
    }
    profile_out = dict(profile_for_verdict(profile))
    for field in PROFILE_FIELDS:
        if field in values:
            profile_out[field] = values[field]
    # M11 reads numbers and ids only: the quotes and the assessment stay out of the engine input
    score_dicts = [s.model_dump(mode="json", exclude={"facts", "assessment"}) for s in scores]
    return {
        "idea_id": idea_id,
        "version": version,
        "run_id": run_id,
        "profile": profile_out,
        "scores": score_dicts,
        "gate_inputs": gate,
        "objections_accepted": list(objections),
    }


REPLAY_DECISION = "m11_verdict"  # name of the trace decision that M13 replay reads
REPLAY_INPUT_LIMIT = 32_768  # the engine input is numbers and ids: far above the 4 KB default
_REPLAY_SCORE_KEYS = ("dimension", "score", "confidence", "evidence_ids")


_TOKEN = re.compile(r"[A-Za-z0-9_#.:-]{1,128}")
GATE_TEXT_MARKER = "[text]"  # truthy: the gate still fires in replay, the model text stays out


def _gate_token(value: Any) -> str | None:
    """A gate input is model text (risk blocker, duplicate product). Replay needs only whether it is
    set, so a short id-like value is kept and anything else becomes a marker."""
    if not isinstance(value, str) or not value.strip():
        return None
    return value if _TOKEN.fullmatch(value) else GATE_TEXT_MARKER


def _replay_gates(gates: Any) -> Any:
    if not isinstance(gates, Mapping):
        return gates
    return {
        **gates,
        "risk_blocker": _gate_token(gates.get("risk_blocker")),
        "duplicate_of": _gate_token(gates.get("duplicate_of")),
    }


def replay_record(
    request: Mapping[str, Any], verdict: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """What M13 needs to re-run M11 offline: the engine inputs and the verdict M11 returned.

    Only numbers and ids are kept: the scorer's free-text ``reason`` and ``features`` stay out of
    the trace (docs/harness/13 §8). The summary is copied from M11's answer, never computed here.
    """
    engine_input = {
        "idea_id": request.get("idea_id"),
        "version": request.get("version"),
        "run_id": request.get("run_id"),
        "profile": request.get("profile"),
        "scores": [{k: s.get(k) for k in _REPLAY_SCORE_KEYS} for s in request.get("scores") or []],
        "gate_inputs": _replay_gates(request.get("gate_inputs")),
        "objections_accepted": request.get("objections_accepted") or [],
    }
    summary = {k: verdict.get(k) for k in ("verdict", "stability", "score", "confidence", "gates")}
    summary["versions"] = verdict.get("versions")
    return engine_input, summary


# ---- clarifying questions ------------------------------------------------------------------
def pending_unknowns(
    extra: Mapping[str, Any],
    overrides: Mapping[str, float],
    declared: list[dict[str, Any]],
    asked: list[str],
    vetted: Iterable[str] = (),
) -> list[UnknownSpec]:
    """Unknowns still worth a VOI check, in priority order; at most ``MAX_QUESTIONS`` in total."""
    if len(asked) >= MAX_QUESTIONS:
        return []
    specs: list[UnknownSpec] = []
    effort = _number(extra.get("estimated_effort_hours"))
    if effort and "estimated_effort_hours" not in overrides:
        specs.append(
            UnknownSpec(
                scope="gate_input",
                field="estimated_effort_hours",
                range=(round(effort * 0.5), min(EFFORT_CAP, round(effort * 2))),
                question="About how many hours will building this take you?",
            )
        )
    specs.extend(UnknownSpec.model_validate(d) for d in declared)
    seen: set[str] = set(vetted)  # already checked: the answer could not change the verdict
    pending: list[UnknownSpec] = []
    for spec in specs:
        if spec.field in overrides or spec.field in asked or spec.field in seen:
            continue
        seen.add(spec.field)
        pending.append(spec)
    return pending[: MAX_QUESTIONS - len(asked)]


def effort_question() -> dict[str, Any]:
    """Mandatory question: M11 needs the build hours and the scorers gave no usable estimate."""
    return {
        "question_id": "q_estimated_effort_hours",
        "field": "estimated_effort_hours",
        "scope": "gate_input",
        "text": "About how many hours will building this take you?",
        "range": [0, EFFORT_CAP],
        "required": True,
        "why_it_matters": (
            "No verdict can be given without an effort estimate; "
            "the scorers could not provide one and we will not guess."
        ),
    }


def voi_request(verdict_request: dict[str, Any], spec: UnknownSpec) -> dict[str, Any]:
    return {
        "input": verdict_request,
        "unknown": {"scope": spec.scope, "field": spec.field},
        "range": [spec.range[0], spec.range[1]],
    }


_FIELD_PHRASES = {
    "estimated_effort_hours": "your build time (in hours)",
    "hours_per_week": "your hours per week",
    "weeks_available": "your weeks available",
    "team_size": "your team size",
}


def _phrase(field: str) -> str:
    """A field in words a person reads; unknown fields fall back to the name without underscores."""
    return _FIELD_PHRASES.get(field, field.replace("_", " "))


def _shown(verdict: str) -> str:
    """The verdict as the student sees it (the engine's INSUFFICIENT_EVIDENCE is a code)."""
    return "NOT ENOUGH EVIDENCE" if verdict == "INSUFFICIENT_EVIDENCE" else verdict


def question_payload(
    spec: UnknownSpec, *, low: tuple[str, float], high: tuple[str, float]
) -> dict[str, Any]:
    return {
        "question_id": f"q_{spec.field}",
        "field": spec.field,
        "scope": spec.scope,
        "required": False,
        "text": spec.question or f"What is the value of {spec.field}?",
        "range": list(FIELD_RANGES[spec.field]),  # what the user may answer, not the VOI probe
        "why_it_matters": (
            f"Your answer can change the verdict: it is {_shown(low[0])} if {_phrase(spec.field)} "
            f"is {low[1]:g}, but {_shown(high[0])} if it is {high[1]:g}."
        ),
    }


# ---- claims --------------------------------------------------------------------------------
def _numbers_in(value: Any, out: list[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int | float):
        if math.isfinite(value):
            out.append(float(value))
    elif isinstance(value, Mapping):
        for v in value.values():
            _numbers_in(v, out)
    elif isinstance(value, list | tuple):
        for v in value:
            _numbers_in(v, out)


# why M12 removed a claim, when a second answer from the scorer can change it: a name, a number or a
# quote that does not hold. "relevance judge unavailable" is not here: asking again cannot help.
_REPAIRABLE = (
    "competitor not in knowledge base",
    "name not in cited evidence",
    "number not in",
    "quote is not in the cited card",
    "quote contains an instruction",
    "quote is too short",
    "quote is not about this idea",
    "quote does not support",
    "no fact cited",
    "evidence id missing",
)


def repairable(reason: str) -> bool:
    return reason.startswith(_REPAIRABLE)


def known_numbers(
    features: Mapping[str, Any] | None, profile: Mapping[str, Any] | None
) -> list[float]:
    """Numbers an assessment may quote: every number of the features and the profile, plus the
    hours the student has in total (weekly hours x weeks)."""
    found: list[float] = []
    _numbers_in(dict(features or {}), found)
    _numbers_in(dict(profile or {}), found)
    hours, weeks = (profile or {}).get("hours_per_week"), (profile or {}).get("weeks_available")
    if isinstance(hours, int | float) and isinstance(weeks, int | float):
        found.append(float(hours) * float(weeks))
    return list(dict.fromkeys(found))[:64]


def build_claims(
    scores: list[DimensionScore],
    *,
    idea: str | None = None,
    features: Mapping[str, Any] | None = None,
    profile: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """One claim per scored dimension. A score with facts (scorer@v4) is sent structured: the
    assessment as text, the verbatim quotes as facts, the idea and the numbers of the features and
    profile for M12's relevance and number checks. Other scores are sent as before."""
    numbers = known_numbers(features, profile)
    claims: list[dict[str, Any]] = []
    for s in scores:
        if s.score is None or not s.evidence_ids:
            continue
        claim: dict[str, Any] = {
            "claim_id": f"cl_{s.dimension}",
            "text": (s.reason or f"{s.dimension} score {s.score}")[:CLAIM_TEXT_MAX],
            "evidence_ids": list(s.evidence_ids),
            "dimension": s.dimension,
        }
        if s.facts:
            claim["text"] = (s.assessment or s.reason or "")[:CLAIM_TEXT_MAX]
            claim["facts"] = [{"evidence_id": f.evidence_id, "quote": f.quote} for f in s.facts]
            claim["evidence_ids"] = list(dict.fromkeys(f.evidence_id for f in s.facts))
            if idea:
                claim["idea"] = idea[:4000]
            if numbers:
                claim["known_numbers"] = numbers
        claims.append(claim)
    return claims


def apply_claim_results(
    scores: list[DimensionScore], results: list[dict[str, Any]]
) -> tuple[list[DimensionScore], list[str]]:
    """Unsupported (or unchecked) claims are removed: their dimension abstains. Fail closed."""
    supported = {r["claim_id"]: bool(r.get("supported")) for r in results}
    removed: list[str] = []
    out: list[DimensionScore] = []
    for s in scores:
        claim_id = f"cl_{s.dimension}"
        if s.score is not None and s.evidence_ids and not supported.get(claim_id, False):
            removed.append(claim_id)
            out.append(
                s.model_copy(
                    update={
                        "score": None,
                        "confidence": 0.0,
                        "evidence_ids": [],
                        "abstained": True,
                        "reason": "abstained: claim not supported by its evidence",
                    }
                )
            )
        else:
            out.append(s)
    return out, removed


__all__ = ["GATE_FIELDS", "MAX_QUESTIONS", "UnknownSpec"]


# ---- suggested changes and the what-if diff----------------------------------------------------
MAX_CHANGES = 3


def _score_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return float(value)


def change_candidates(what_would_make_go: list[Any]) -> list[dict[str, Any]]:
    """M11 dimension deltas that are usable for M8 ``/suggest-changes`` (at most three)."""
    out: list[dict[str, Any]] = []
    for entry in what_would_make_go:
        if not isinstance(entry, Mapping) or entry.get("dimension") not in DIMENSIONS:
            continue
        frm, to = _score_number(entry.get("from")), _score_number(entry.get("to"))
        if frm is None or to is None or not 0 <= frm < to <= 5:
            continue
        out.append(
            {
                "dimension": entry["dimension"],
                "from": frm,
                "to": to,
                "new_verdict": entry.get("new_verdict"),
            }
        )
    return out[:MAX_CHANGES]


def build_diff(base: Mapping[str, Any], new: Mapping[str, Any]) -> dict[str, Any]:
    """Plain comparison of two cards; it only reads M11's outputs."""
    before = {s["dimension"]: s.get("score") for s in base.get("scores") or []}
    after = {s["dimension"]: s.get("score") for s in new.get("scores") or []}
    rows: list[dict[str, Any]] = []
    for dim in DIMENSIONS:
        b, a = _score_number(before.get(dim)), _score_number(after.get(dim))
        if b is not None and a is not None:
            rows.append({"dimension": dim, "from": b, "to": a, "delta": round(a - b, 6)})
    return {
        "verdict_from": base.get("verdict"),
        "verdict_to": new.get("verdict"),
        "verdict_changed": base.get("verdict") != new.get("verdict"),
        "score_from": base.get("score"),
        "score_to": new.get("score"),
        "dimensions": rows,
    }


# ---- why a dimension has no score (PDF U10: say what was missing, do not guess) ---
CAUSE_NO_EVIDENCE = "no_evidence"
CAUSE_CLAIM_REMOVED = "claim_removed"
CAUSE_SCORING_FAILED = "scoring_failed"


def abstention_causes(
    scores: list[dict[str, Any]], claim_results: list[dict[str, Any]]
) -> dict[str, dict[str, str]]:
    """dimension -> {cause, detail} for every dimension without a number.

    The engine only sees a null score, so it cannot tell a missing passage from a rate limit or a
    claim the critic removed. The orchestrator can: it has the scorer's reason and the critic's.
    """
    critic = {r.get("claim_id"): str(r.get("reason", "")) for r in claim_results}
    out: dict[str, dict[str, str]] = {}
    for s in scores:
        if s.get("score") is not None:
            continue
        dim, reason = str(s.get("dimension")), str(s.get("reason", ""))
        if reason.startswith(("scorer error", "abstained: scorers unavailable")):
            out[dim] = {"cause": CAUSE_SCORING_FAILED, "detail": reason}
        elif "claim not supported" in reason:
            out[dim] = {
                "cause": CAUSE_CLAIM_REMOVED,
                "detail": critic.get(f"cl_{dim}", "its reason was not supported by the cited text"),
            }
        else:
            out[dim] = {"cause": CAUSE_NO_EVIDENCE, "detail": reason or "no evidence"}
    return out


RELATED_MAX = 10
RELATED_PER_CARD = 2
RELATED_QUOTE_CHARS = 240


def related_items(evidence: list[dict[str, Any]], cited: set[str]) -> list[dict[str, str | None]]:
    """Retrieved passages that no score cites, for the student to look at ("What we found").

    At most ``RELATED_MAX`` items, best rank first, at most ``RELATED_PER_CARD`` per card. This is
    shown beside the verdict only: it is not evidence, never reaches M11 or M12, and changes no
    score, citation or verdict.
    """
    ranked = sorted(
        (e for e in evidence if e.get("evidence_id") not in cited),
        key=lambda e: (e.get("rank") is None, e.get("rank") or 0),
    )
    per_card: dict[str, int] = {}
    out: list[dict[str, str | None]] = []
    for e in ranked:
        card = str(e.get("card_id") or e.get("evidence_id"))
        if per_card.get(card, 0) >= RELATED_PER_CARD:
            continue
        per_card[card] = per_card.get(card, 0) + 1
        published = str(e.get("published_at") or "")
        out.append(
            {
                "card_name": html.unescape(str(e.get("card_name") or ""))[:120] or None,
                "platform": str(e.get("source") or "") or None,
                "month": published[:7] or None,
                "quote": html.unescape(str(e.get("quote") or ""))[:RELATED_QUOTE_CHARS] or None,
                "url": str(e.get("url") or "") or None,
            }
        )
        if len(out) >= RELATED_MAX:
            break
    return out


def explain_abstentions(causes: dict[str, dict[str, str]]) -> tuple[list[str], list[str]]:
    """(reasons, missing) in words a student can act on, one line per dimension."""
    label = {
        CAUSE_NO_EVIDENCE: "found nothing in the knowledge base that bears on it",
        CAUSE_CLAIM_REMOVED: "a score was proposed but removed, because its reason was not "
        "backed by the text it cited",
        CAUSE_SCORING_FAILED: "the scoring model failed (limit or outage), which is not a lack "
        "of evidence: run it again later",
    }
    missing = [
        f"{d.replace('_', ' ')}: {label[c['cause']]}"
        + (f" ({c['detail'][:120]})" if c["cause"] == CAUSE_CLAIM_REMOVED else "")
        for d, c in causes.items()
    ]
    counts = {k: sum(1 for c in causes.values() if c["cause"] == k) for k in label}
    reasons = [
        f"For {n} of the {len(causes)} dimensions without a score, {label[k]}"
        for k, n in counts.items()
        if n
    ]
    return reasons, missing


def engine_lines(lines: Any, generic_prefix: str) -> list[str]:
    """The engine's own lines minus its generic 'a score is null' ones (we explain those)."""
    if not isinstance(lines, list):
        return []
    return [str(x) for x in lines if not str(x).startswith(generic_prefix)]

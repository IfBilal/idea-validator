"""Nodes of the Validate graph (docs/harness/07 §2).

Each node is ``async (state) -> partial update``. Nodes call other modules only through the typed
clients and only via ``StepRunner`` (budget, timeout, memo, trace). They never compute, adjust,
round or override a verdict: the verdict in the card is exactly what M11 returned.
"""

import asyncio
import re
from collections.abc import Awaitable
from typing import Any

from langgraph.types import interrupt
from pydantic import ValidationError

from common.budget import Spend
from common.errors import (
    BudgetExceeded,
    Conflict,
    DomainError,
    NotFound,
    RateLimited,
    Unavailable,
    UpstreamError,
    UpstreamTimeout,
)
from common.schemas import DimensionScore, EvidenceItem, Verdict
from svc_orchestrator.models.api import UnknownSpec

from ..models.state import RunStatus, ValidateState
from . import builders
from .cache_keys import verdict_cache_key
from .guard import Node, guard
from .run_context import RunContext

# A failed call of one of these kinds means the dependency is down or throttling: asking again for
# the next candidate only multiplies the load (a 4xx for one candidate is not an outage).
OUTAGE_ERRORS = (UpstreamError, UpstreamTimeout, RateLimited, Unavailable)


TYPED_TITLE_MAX = 200  # the limits of the M8 Skeptic's typed-idea input
TYPED_SUMMARY_MAX = 1000


def typed_idea(state: ValidateState) -> dict[str, Any]:
    """The student's own idea as the Skeptic's typed input: reference, title, summary.

    Nothing else is invented (no features, no gap): the Skeptic fetches its own evidence."""
    text = " ".join(state.idea_text.split())
    title = " ".join((state.title or "").split())
    if not title:  # first sentence of the text, else its first words
        first = re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0]
        title = first
    return {
        "idea_ref": state.idea_id,
        "title": title[:TYPED_TITLE_MAX].strip() or "idea",
        "summary": text[:TYPED_SUMMARY_MAX].strip() or "idea",
    }


Update = dict[str, Any]


MAX_EVIDENCE = 30
SCOUT_SOURCES = ("hackernews", "github", "reddit")
SCOUT_ACTION = "deep_search"


_URL = re.compile(r"https?://[^\s)]+")


def _why(exc: DomainError) -> str:
    """Error text for a user-facing note: internal addresses stay in the trace, not here."""
    text = _URL.sub("an internal service", exc.message)
    if "HTTP 429" in text:
        return "the model provider's rate limit was hit; try again in a few minutes"
    return text


def _norm(text: str) -> str:
    """Whitespace-insensitive form of the idea text for memo hashes (like the cache key)."""
    return " ".join(text.split())


def _dump_verdict(verdict: Verdict) -> dict[str, Any]:
    return verdict.model_dump(mode="json", by_alias=True)


def _scores(state: ValidateState) -> list[DimensionScore]:
    return [DimensionScore.model_validate(s) for s in state.scores]


def _failed_dimensions(errors: Any) -> list[str]:
    if not isinstance(errors, list):
        return []
    dims = [str(e.get("dimension") or e.get("scorer")) for e in errors if isinstance(e, dict)]
    return sorted(set(dims))


class ValidateNodes:
    def __init__(self, ctx: RunContext) -> None:
        self.ctx = ctx
        self.cfg = ctx.config
        self.t = ctx.config.timeouts

    # ---- guard: map failures to run status, announce the transition --------------------------
    def guarded(
        self, name: str, fn: Node[ValidateState], *, announce: bool = True
    ) -> Node[ValidateState]:
        return guard(self.ctx, name, fn, announce=announce)

    def _step(self, state: ValidateState, step: str, **kw: Any) -> Awaitable[Any]:
        return self.ctx.runner.run(state.memo, step, **kw)

    # ---- REWRITE (what-if only) ------------------------------------------------------------
    async def rewrite_entry(self, state: ValidateState) -> Update:
        if state.whatif is None:
            return {}  # a plain validate run: nothing to do, nothing announced
        return await self.guarded("REWRITE", self.rewrite)(state)

    async def rewrite(self, state: ValidateState) -> Update:
        """Apply one change to the base version's text, save it as a new version (M2)."""
        spec = state.whatif or {}
        profile = self.ctx.clients.profile

        async def load() -> Any:
            found = await profile.get_idea_version(
                state.user_id, state.idea_id, int(spec["base_version"])
            )
            return {"text": found.text, "card": found.card}

        base = await self._step(
            state,
            "whatif_base",
            tool="m2.get_idea_version",
            inputs={"idea_id": state.idea_id, "version": spec["base_version"]},
            call=load,
            timeout_s=self.t.profile,
            memoise=False,
        )
        change_text = spec.get("custom_change")
        if change_text is None:
            wanted = spec.get("change_id")
            options = base.value["card"].get("changes") or []
            match = next((c for c in options if c.get("change_id") == wanted), None)
            if match is None:
                raise NotFound(f"the base version has no proposed change {wanted!r}")
            change_text = match["text"]

        async def rewrite() -> Any:
            done = await self.ctx.clients.ideation.rewrite(
                self.ctx.run_id, base.value["text"], change_text
            )
            checked = builders.check_rewrite(done.new_text, base.value["text"])
            return {"new_text": checked, "change_note": done.change_note[:500]}

        written = await self._step(
            state,
            "rewrite",
            tool="m8.rewrite",
            inputs={"idea": base.value["text"], "change": change_text},
            call=rewrite,
            timeout_s=self.t.llm,
        )

        return {
            "idea_text": written.value["new_text"],
            "idea_version": int(spec["base_version"]) + 1,  # saved with the card, once, at the end
            "change_note": written.value["change_note"],
            "base_card": base.value["card"],
            "memo": written.memo_update,
        }

    # ---- INTAKE ------------------------------------------------------------------------------
    async def intake(self, state: ValidateState) -> Update:
        c = self.ctx.clients

        async def profile() -> Any:
            return (await c.profile.get_profile(state.user_id)).model_dump(mode="json")

        async def versions() -> Any:
            return (await c.verdict.config()).model_dump()

        p = await self._step(
            state,
            "intake_profile",
            tool="m2.get_profile",
            inputs={"user_id": state.user_id},
            call=profile,
            timeout_s=self.t.profile,
            memoise=False,  # the profile can change between runs: always read it fresh
        )
        v = await self._step(
            state,
            "verdict_config",
            tool="m11.config",
            inputs={},
            call=versions,
            timeout_s=self.t.verdict,
            memoise=False,
        )
        cfg = v.value
        versions_map = {
            "engine": cfg["engine"],
            "rubrics": cfg["rubrics"],
            "profile_weights": cfg["weights"],
        }
        profile_version = p.value.get("version")
        if not isinstance(profile_version, int) or profile_version < 1:
            raise UpstreamError("M2 returned a profile without a version; refusing to guess one")
        key = verdict_cache_key(
            idea_id=state.idea_id,
            idea_version=state.idea_version,
            idea_text=state.idea_text,
            profile_version=profile_version,
            rubrics_version=f"{cfg['rubrics']}.{builders.EVIDENCE_PLAN}",
            weights_version=cfg["weights"],
            engine_version=cfg["engine"],
        )
        return {
            "profile": p.value,
            "versions": versions_map,
            "rubric_versions": cfg["rubric_versions"],
            "cache_key": key,
            "memo": {**p.memo_update, **v.memo_update},
        }

    # ---- CACHE_CHECK -------------------------------------------------------------------------
    async def cache_check(self, state: ValidateState) -> Update:
        if state.overrides or not state.cache_key:
            return {"notes": ["verdict cache skipped: user-supplied values change the result"]}
        key = state.cache_key
        try:
            out = await self._step(
                state,
                "cache_check",
                tool="m2.cache_get",
                inputs={"key": key},
                call=lambda: self._cache_get(key),
                timeout_s=self.t.cache,
                memoise=False,
            )
        except BudgetExceeded:
            raise
        except DomainError as exc:  # the cache is an optimisation: a miss is always safe
            return {"notes": [f"verdict cache unavailable: {_why(exc)}"]}
        card = out.value
        if not _valid_cached_card(card) or _key_mismatch(card, state) is not None:
            return {"memo": out.memo_update}
        self.ctx.runner.decision("cache_hit", {"key": key}, {"to": "card"})
        return {"cache_hit": True, "cached_card": card, "memo": out.memo_update}

    async def _cache_get(self, key: str) -> Any:
        return await self.ctx.clients.profile.get_cached_verdict(key) or {}

    # ---- EVIDENCE ----------------------------------------------------------------------------
    async def evidence(self, state: ValidateState) -> Update:
        pass_no = 2 if state.deep_search_done else 1
        plan = builders.evidence_plan(state.idea_text)
        queries = [q for q, _ in plan]

        async def search(query: str, sources: tuple[str, ...]) -> Any:
            result = await self.ctx.clients.kb.search(
                query, run_id=self.ctx.run_id, sources=sources
            )
            return {
                "items": [i.model_dump(mode="json") for i in result.items],
                "skipped": result.skipped,
            }

        results = await asyncio.gather(
            *(
                self._step(
                    state,
                    "evidence",
                    tool="m6.search",
                    inputs={"query": q, "pass": pass_no},
                    call=lambda q=q, src=src: search(q, src),
                    timeout_s=self.t.kb_search,
                )
                for q, src in plan
            ),
            return_exceptions=True,
        )
        for r in results:
            if isinstance(r, BudgetExceeded):
                raise r
        failures = [r for r in results if isinstance(r, BaseException)]
        outcomes = [r for r in results if not isinstance(r, BaseException)]
        if not outcomes:
            raise failures[0]  # M6 is down: the run fails with a clear error
        notes: list[str] = []
        degraded = False
        if failures:
            notes.append(f"{len(failures)} of {len(queries)} evidence searches failed")
            degraded = True
        skipped = sum(int(o.value.get("skipped", 0)) for o in outcomes)
        if skipped:
            notes.append(f"{skipped} malformed evidence items were dropped")
        items = builders.merge_evidence(
            [EvidenceItem.model_validate(i) for i in o.value["items"]] for o in outcomes
        )[:MAX_EVIDENCE]
        n_sources, n_platforms = builders.evidence_stats(items)
        thin = builders.is_thin(n_sources, n_platforms)
        memo: dict[str, Any] = {}
        for o in outcomes:
            memo.update(o.memo_update)
        update: Update = {
            "evidence": [i.model_dump(mode="json") for i in items],
            "n_sources": n_sources,
            "n_platforms": n_platforms,
            "wants_deep_search": thin
            and self.cfg.deep_search_pages > 0
            and not state.deep_search_done,
            "notes": notes,
            "memo": memo,
        }
        if degraded:
            update["degraded"] = True
        self.ctx.runner.decision(
            "evidence_enough",
            {"n_sources": n_sources, "n_platforms": n_platforms},
            {
                "thin": thin,
                "to": "deep_search_decision" if update["wants_deep_search"] else "features",
            },
        )
        return update

    # ---- DEEP_SEARCH_DECISION / WAIT_APPROVAL / SCOUT ------------------------------------------
    async def deep_search_decision(self, state: ValidateState) -> Update:
        ledger = self.ctx.ledger
        pages, estimate = self.cfg.deep_search_pages, self.cfg.deep_search_cost_usd
        blocked = [
            f
            for f in await ledger.exceeded_fields(Spend(steps=1 + len(SCOUT_SOURCES), pages=pages))
            if f != "cost_usd"
        ]
        if blocked:  # steps/pages/tokens cannot be raised by an approval
            return {
                "deep_search_done": True,
                "wants_deep_search": False,
                "notes": [f"deep search skipped: it would exceed the {', '.join(blocked)} budget"],
            }
        spent, limits = await ledger.spent(), await ledger.limits()
        threshold = limits.approval_threshold_usd
        local_needs = threshold is not None and spent.cost_usd + estimate > threshold + 1e-9
        notes: list[str] = []

        async def evaluate() -> Any:
            return (
                await self.ctx.clients.critic.evaluate_approval(
                    self.ctx.run_id, SCOUT_ACTION, estimate
                )
            ).model_dump()

        try:
            out = await self._step(
                state,
                "approval_evaluate",
                tool="m12.approval_evaluate",
                inputs={"action": SCOUT_ACTION, "estimate": estimate, "spent": spent.cost_usd},
                call=evaluate,
                timeout_s=self.t.approval,
            )
            needs = bool(out.value["needs_approval"]) or local_needs
            memo = out.memo_update
        except BudgetExceeded:
            raise
        except DomainError as exc:  # spending money needs consent: ask when the guard is down
            needs, memo = True, {}
            notes.append(f"approval check unavailable ({_why(exc)}); asking the user")
        self.ctx.runner.decision(
            "deep_search_needs_approval",
            {"estimated_cost_usd": estimate, "spent_usd": spent.cost_usd},
            {"needs_approval": needs, "to": "await_approval" if needs else "scout"},
        )
        if not needs:
            return {"notes": notes, "memo": memo}
        if not state.interactive:  # nobody to ask: skip rather than spend without consent
            return {
                "deep_search_done": True,
                "wants_deep_search": False,
                "notes": [
                    *notes,
                    "deep search skipped: it needs approval and this run is unattended"
                    " (without approval nothing is spent)",
                ],
                "memo": memo,
            }
        approval = {
            "approval_id": f"ap_{self.ctx.run_id}_deep_search",
            "action": SCOUT_ACTION,
            "estimated_cost_usd": estimate,
            "spent_usd": spent.cost_usd,
            "budget_usd": limits.max_cost_usd,
            "description": f"Scout up to {pages} more pages to find more evidence",
        }
        await self.ctx.emitter.emit("approval_required", **approval)
        return {"pending_approval": approval, "notes": notes, "memo": memo}

    async def await_approval(self, state: ValidateState) -> Update:
        approval = state.pending_approval or {}
        decision = interrupt({"type": "approval", **approval})
        approved = decision == "approve"
        self.ctx.runner.decision(
            "approval_outcome",
            {"approval_id": approval.get("approval_id")},
            {"approved": approved, "to": "scout" if approved else "features"},
        )
        if approved:
            await self.ctx.ledger.raise_cost_limit(float(approval.get("estimated_cost_usd", 0)))
            return {"approval_decision": "approved", "pending_approval": None}
        return {
            "approval_decision": "declined",
            "pending_approval": None,
            "deep_search_done": True,
            "wants_deep_search": False,
            "notes": ["deep search declined: continuing with the evidence already collected"],
        }

    async def scout(self, state: ValidateState) -> Update:
        per_source = max(1, self.cfg.deep_search_pages // len(SCOUT_SOURCES))
        query = " ".join(state.idea_text.split())[:200]

        async def one(source: str) -> Any:
            return await self.ctx.clients.scouts.scout(source, max_pages=per_source, query=query)

        results = await asyncio.gather(
            *(
                self._step(
                    state,
                    "scout",
                    tool="m4.scout",
                    inputs={"source": s, "query": query, "max_pages": per_source},
                    call=lambda s=s: one(s),
                    timeout_s=self.t.scout,
                    estimate=Spend(steps=1, pages=per_source),
                )
                for s in SCOUT_SOURCES
            ),
            return_exceptions=True,
        )
        for r in results:
            if isinstance(r, BudgetExceeded):
                raise r
        failed = [r for r in results if isinstance(r, BaseException)]
        memo: dict[str, Any] = {}
        for r in results:
            if not isinstance(r, BaseException):
                memo.update(r.memo_update)
        update: Update = {
            "deep_search_done": True,
            "wants_deep_search": False,
            "memo": memo,
            "notes": [
                f"deep search scouted {len(results) - len(failed)} of {len(results)} sources"
            ],
        }
        if failed:
            update["degraded"] = True
        return update

    # ---- FEATURES ----------------------------------------------------------------------------
    async def features(self, state: ValidateState) -> Update:
        ids = [e["evidence_id"] for e in state.evidence]

        async def call() -> Any:
            profile = builders.profile_for_analyst(state.profile or {})
            return await self.ctx.clients.analyst.features(state.idea_text, ids, profile)

        try:
            out = await self._step(
                state,
                "features",
                tool="m7.features",
                inputs={
                    "idea": _norm(state.idea_text),
                    "evidence_ids": ids,
                    "profile": state.profile,
                },
                call=call,
                timeout_s=self.t.features,
            )
        except BudgetExceeded:
            raise
        except DomainError as exc:  # scorers can still run (and abstain) without features
            return {
                "features": {},
                "degraded": True,
                "notes": [f"features unavailable ({_why(exc)}); scoring without them"],
            }
        return {"features": out.value, "memo": out.memo_update}

    # ---- SCORERS -----------------------------------------------------------------------------
    async def scorers(self, state: ValidateState) -> Update:
        items = [EvidenceItem.model_validate(e) for e in state.evidence]
        allowed = {i.evidence_id for i in items}

        async def call() -> Any:
            result = await self.ctx.clients.validators.score_all(
                run_id=self.ctx.run_id,
                idea=state.idea_text,
                profile=state.profile or {},
                evidence=builders.scorer_evidence(items),
                features=state.features,
            )
            return {"scores": result.scores, "extra": result.extra, "errors": result.errors}

        try:
            out = await self._step(
                state,
                "scorers",
                tool="m9.score_all",
                inputs={
                    "idea": _norm(state.idea_text),
                    "evidence_ids": sorted(allowed),
                    "features": state.features,
                    "profile": state.profile,
                    "rubrics": state.rubric_versions,
                },
                call=call,
                timeout_s=self.t.scorer,
            )
        except BudgetExceeded:
            raise
        except DomainError as exc:  # after retries (and M10's own fallback): abstain, never invent
            scores = builders.abstain_all(
                state.rubric_versions, f"scorers unavailable: {_why(exc)}"
            )
            return {
                "scores": [s.model_dump(mode="json") for s in scores],
                "degraded": True,
                "notes": [f"scorers failed after retries ({_why(exc)}); every dimension abstained"],
            }
        scores = builders.parse_scores(out.value["scores"], allowed, state.rubric_versions)
        extra = out.value["extra"]
        notes: list[str] = []
        abstained = [s.dimension for s in scores if s.score is None]
        if abstained:
            notes.append(f"abstained: {', '.join(abstained)}")
        update: Update = {
            "scores": [s.model_dump(mode="json") for s in scores],
            "scorer_extra": extra,
            "memo": out.memo_update,
            "notes": notes,
        }
        if failed := _failed_dimensions(out.value.get("errors")):
            # a scorer error is a model outage, not missing evidence: say so and never cache it
            notes.append(
                f"scoring failed for {', '.join(failed)}; those dimensions are not evidence-based"
            )
            update["degraded"] = True
        return update

    # ---- CLARIFY -----------------------------------------------------------------------------
    def _verdict_request(
        self, state: ValidateState, scores: list[DimensionScore]
    ) -> dict[str, Any]:
        return builders.build_verdict_request(
            idea_id=state.idea_id,
            version=state.idea_version,
            run_id=self.ctx.run_id,
            profile=state.profile or {},
            scores=scores,
            n_sources=state.n_sources,
            n_platforms=state.n_platforms,
            extra=state.scorer_extra,
            overrides=state.overrides,
            answers=state.answers,
            objections=state.objections,
        )

    async def clarify_check(self, state: ValidateState) -> Update:
        if builders.effort_is_unknown(state.scorer_extra, state.overrides, state.answers):
            return await self._ask_for_effort(state)
        if not state.interactive:
            return {"pending_question": None}
        specs = builders.pending_unknowns(
            state.scorer_extra, state.overrides, state.unknowns, state.asked, state.vetted
        )
        scores = _scores(state)
        vetted: list[str] = []
        notes: list[str] = []
        memo: dict[str, Any] = {}
        for spec in specs:
            request = builders.voi_request(self._verdict_request(state, scores), spec)

            async def call(request: dict[str, Any] = request) -> Any:
                return (await self.ctx.clients.verdict.voi(request)).model_dump()

            try:
                out = await self._step(
                    state,
                    "value_of_information",
                    tool="m11.value_of_information",
                    inputs=request,
                    call=call,
                    timeout_s=self.t.verdict,
                )
            except BudgetExceeded:
                raise
            except DomainError as exc:  # no VOI means no question; /verdict decides if M11 is down
                vetted.append(spec.field)
                notes.append(f"could not check whether {spec.field} matters ({_why(exc)})")
                continue
            memo.update(out.memo_update)
            if out.value["verdict_changes"]:
                question = builders.question_payload(
                    spec,
                    low=(out.value["low"]["verdict"], out.value["low"]["value"]),
                    high=(out.value["high"]["verdict"], out.value["high"]["value"]),
                )
                self.ctx.runner.decision(
                    "ask_question",
                    {"field": spec.field},
                    {"asked": True, "why": question["why_it_matters"], "to": "await_answer"},
                )
                await self.ctx.emitter.emit(
                    "question",
                    question_id=question["question_id"],
                    field=question["field"],
                    required=question["required"],
                    range=question["range"],
                    text=question["text"],
                    why_it_matters=question["why_it_matters"],
                )
                return {
                    "pending_question": question,
                    "asked": [spec.field],
                    "vetted": vetted,
                    "notes": notes,
                    "memo": memo,
                }
            vetted.append(spec.field)
            self.ctx.runner.decision(
                "skip_question", {"field": spec.field}, {"asked": False, "why": "verdict unchanged"}
            )
        return {"pending_question": None, "vetted": vetted, "notes": notes, "memo": memo}

    async def _ask_for_effort(self, state: ValidateState) -> Update:
        """M11 requires the build hours. Ask once (within the cap); never send a made-up value."""
        field = "estimated_effort_hours"
        if (
            not state.interactive
            or field in state.asked
            or len(state.asked) >= builders.MAX_QUESTIONS
        ):
            self.ctx.runner.decision(
                "missing_input", {"field": field}, {"verdict": None, "to": "card"}
            )
            return {
                "missing_inputs": [field],
                "notes": [f"no {field}: finished without a verdict instead of guessing one"],
            }
        question = builders.effort_question()
        self.ctx.runner.decision(
            "ask_question",
            {"field": field},
            {"asked": True, "why": question["why_it_matters"], "to": "await_answer"},
        )
        await self.ctx.emitter.emit(
            "question",
            question_id=question["question_id"],
            field=question["field"],
            required=question["required"],
            range=question["range"],
            text=question["text"],
            why_it_matters=question["why_it_matters"],
        )
        return {"pending_question": question, "asked": [field]}

    async def await_answer(self, state: ValidateState) -> Update:
        question = state.pending_question or {}
        answer = interrupt({"type": "question", **question})
        field = str(question.get("field"))
        if isinstance(answer, int | float) and not isinstance(answer, bool):
            return {"answers": {field: float(answer)}, "pending_question": None}
        if question.get("required"):
            note = f"no answer for {field}: it is required, so no verdict can be given"
        else:
            note = f"no answer for {field}: used the scorer's estimate instead (result not cached)"
        return {
            "answers": {field: None},  # NO_ANSWER (a timeout) or anything that is not a number
            "pending_question": None,
            "degraded": True,
            "notes": [note],
        }

    # ---- VERDICT (M11 only) --------------------------------------------------------------------
    async def verdict(self, state: ValidateState) -> Update:
        return await self._verdict(state, "verdict", recomputed=False)

    async def recompute(self, state: ValidateState) -> Update:
        update = await self._verdict(state, "verdict_recompute", recomputed=True)
        update["notes"] = [
            "unsupported claims were removed and the verdict was recomputed without them"
        ]
        return update

    async def _verdict(self, state: ValidateState, step: str, *, recomputed: bool) -> Update:
        request = self._verdict_request(state, _scores(state))

        async def call() -> Any:
            return _dump_verdict(await self.ctx.clients.verdict.verdict(request))

        out = await self._step(
            state, step, tool="m11.verdict", inputs=request, call=call, timeout_s=self.t.verdict
        )
        if out.value.get("idea_id") != state.idea_id or out.value.get("version") != (
            state.idea_version
        ):
            raise UpstreamError("M11 returned a verdict for a different idea or version")
        engine_input, summary = builders.replay_record(request, out.value)
        self.ctx.runner.decision(
            builders.REPLAY_DECISION, engine_input, summary, input_limit=builders.REPLAY_INPUT_LIMIT
        )  # M13 replay
        return {
            "verdict": out.value,
            "recomputed": recomputed,
            "verdict_final": recomputed,  # a fresh verdict after removed claims is settled
            "verdict_input": request,
            "memo": out.memo_update,
        }

    # ---- CHALLENGE (claim check) -----------------------------------------------------------------
    async def claims_check(self, state: ValidateState) -> Update:
        scores = _scores(state)
        claims = builders.build_claims(
            scores, idea=state.idea_text, features=state.features, profile=state.profile
        )
        if not claims:
            return {"claim_results": [], "verdict_final": True}  # nothing to challenge

        async def call() -> Any:
            response = await self.ctx.clients.critic.check(self.ctx.run_id, claims)
            return [r.model_dump(mode="json") for r in response.results]

        out = await self._step(
            state,
            "claims_check",
            tool="m12.check",
            inputs={"claims": claims},
            call=call,
            timeout_s=self.t.critic,
        )
        new_scores, removed = builders.apply_claim_results(scores, out.value)
        results: list[dict[str, Any]] = out.value
        notes: list[str] = []
        if removed:
            fixed = await self._repair(state, new_scores, claims, results, removed)
            if fixed is not None:
                new_scores, claims, results, removed, notes = fixed
        update: Update = {
            "claim_results": results,
            "claim_defs": claims,
            "removed_claims": removed,
            # claims were removed, or a score was replaced by a repeated answer: either way the
            # scores differ from the ones M11 saw, so M11 must recompute before the card is final
            "verdict_final": not removed and not notes,
            "scores_replaced": bool(notes),
            "memo": out.memo_update,
        }
        if removed or notes:
            update["scores"] = [s.model_dump(mode="json") for s in new_scores]
            update["notes"] = [
                *notes,
                *([f"claims removed as unsupported: {', '.join(removed)}"] if removed else []),
            ]
        if state.whatif is None and not state.skeptic_done:  # a what-if version is not argued again
            await self._skeptic(state, new_scores, update)
        return update

    async def _repair(
        self,
        state: ValidateState,
        scores: list[DimensionScore],
        claims: list[dict[str, Any]],
        results: list[dict[str, Any]],
        removed: list[str],
    ) -> (
        tuple[
            list[DimensionScore], list[dict[str, Any]], list[dict[str, Any]], list[str], list[str]
        ]
        | None
    ):
        """One repeat of the scores M12 rejected for a reason the scorer can fix (plan v3, step 4).

        The scorer is told which program check failed and answers once more; the new answer goes
        through the same M12 check. Whatever still fails stays removed. Reasons that no new answer
        can change (the relevance judge could not be reached) are not repeated.
        """
        reasons = {r["claim_id"]: str(r.get("reason", "")) for r in results}
        dims = [
            c[3:]
            for c in removed
            if c.startswith("cl_") and builders.repairable(reasons.get(c, ""))
        ]
        if not dims:
            return None
        items = [EvidenceItem.model_validate(e) for e in state.evidence]
        allowed = {i.evidence_id for i in items}

        async def rescore() -> Any:
            result = await self.ctx.clients.validators.score_all(
                run_id=self.ctx.run_id,
                idea=state.idea_text,
                profile=state.profile or {},
                evidence=builders.scorer_evidence(items),
                features=state.features,
                only=dims,
                repairs={d: reasons[f"cl_{d}"] for d in dims},
            )
            return {"scores": result.scores}

        try:
            again = await self._step(
                state,
                "scorers_repair",
                tool="m9.score_all",
                inputs={"dimensions": dims, "repairs": {d: reasons[f"cl_{d}"] for d in dims}},
                call=rescore,
                timeout_s=self.t.scorer,
            )
        except BudgetExceeded:
            raise
        except DomainError:
            return None  # the repeat is an extra: a failure leaves the removals as they were
        fresh = {
            s.dimension: s
            for s in builders.parse_scores(again.value["scores"], allowed, state.rubric_versions)
            if s.dimension in dims and s.score is not None
        }
        repeat = builders.build_claims(
            list(fresh.values()),
            idea=state.idea_text,
            features=state.features,
            profile=state.profile,
        )
        if not repeat:
            return None

        async def check_again() -> Any:
            response = await self.ctx.clients.critic.check(self.ctx.run_id, repeat)
            return [r.model_dump(mode="json") for r in response.results]

        try:
            verdicts = await self._step(
                state,
                "claims_check_repair",
                tool="m12.check",
                inputs={"claims": repeat},
                call=check_again,
                timeout_s=self.t.critic,
            )
        except BudgetExceeded:
            raise
        except DomainError:
            return None
        ok = {r["claim_id"] for r in verdicts.value if r.get("supported")}
        by_claim = {r["claim_id"]: r for r in verdicts.value}
        new_claims = {c["claim_id"]: c for c in repeat}
        out_scores = [fresh[s.dimension] if f"cl_{s.dimension}" in ok else s for s in scores]
        out_claims = [new_claims.get(c["claim_id"], c) for c in claims]
        out_results = [by_claim.get(r["claim_id"], r) for r in results]
        still = [c for c in removed if c not in ok]
        notes = (
            [f"repaired after one more answer from the scorer: {', '.join(sorted(ok))}"]
            if ok
            else []
        )
        return out_scores, out_claims, out_results, still, notes

    async def _skeptic(
        self, state: ValidateState, scores: list[DimensionScore], update: Update
    ) -> None:
        """Step 6: M8 objects, M12 keeps the evidence-backed ones, M11 recomputes with them."""
        idea = state.structured_idea or typed_idea(state)
        ref = str(idea.get("idea_ref", state.idea_id))
        score_map: dict[str, dict[str, float]] = {
            ref: {str(s.dimension): s.score for s in scores if s.score is not None}
        }
        update["skeptic_done"] = True
        update["notes"] = list(update.get("notes", []))
        try:

            async def object_() -> Any:
                found = await self.ctx.clients.ideation.skeptic(
                    self.ctx.run_id, [idea], profile=state.profile, scores=score_map
                )
                return [o.model_dump(mode="json") for o in found]

            raised = await self._step(
                state,
                "skeptic",
                tool="m8.skeptic",
                inputs={"idea": idea, "scores": score_map},
                call=object_,
                timeout_s=self.t.llm,
            )
            update["memo"] = {**update["memo"], **raised.memo_update}
            if not raised.value:
                return

            async def filter_() -> Any:
                result = await self.ctx.clients.critic.filter_objections(
                    self.ctx.run_id, raised.value
                )
                return sorted(result.accepted_ids)

            kept = await self._step(
                state,
                "objection_filter",
                tool="m12.objections_filter",
                inputs={"objections": raised.value},
                call=filter_,
                timeout_s=self.t.critic,
            )
            update["memo"] = {**update["memo"], **kept.memo_update}
        except BudgetExceeded:
            raise
        except (
            DomainError
        ) as exc:  # the skeptic is extra scrutiny: failing it must not lose a verdict
            update["degraded"] = True
            update["notes"].append(
                f"the skeptic check could not run ({_why(exc)}), so no objections were applied"
            )
            return
        accepted = [o for o in raised.value if o["objection_id"] in set(kept.value)]
        if accepted:
            known = {o["objection_id"] for o in state.objections}
            fresh = [
                {"dimension": o["dimension"], "objection_id": o["objection_id"]}
                for o in accepted
                if o["objection_id"] not in known
            ]
            update["objections"] = [*state.objections, *fresh]
            update["new_objections"] = bool(fresh)
            update["verdict_final"] = bool(update["verdict_final"]) and not fresh
            update["notes"].append(f"{len(accepted)} objection(s) accepted by the critic")

    # ---- STABILITY -----------------------------------------------------------------------------
    async def stability(self, state: ValidateState) -> Update:
        verdict = state.verdict or {}
        self.ctx.runner.decision(
            "stability",
            {"verdict": verdict.get("verdict")},
            {
                "stability": verdict.get("stability"),
                "sensitivity": verdict.get("sensitivity"),
                "what_would_make_go": len(verdict.get("what_would_make_go") or []),
            },
        )
        if not state.verdict or not state.verdict_final:
            return {}
        return await self._suggest_changes(state, state.verdict)

    async def _suggest_changes(self, state: ValidateState, verdict: dict[str, Any]) -> Update:
        """Step 7: turn M11's dimension deltas into concrete change texts (M8, text only)."""
        candidates = builders.change_candidates(verdict.get("what_would_make_go") or [])
        by_dim = {s["dimension"]: s for s in state.scores}
        known = {e["evidence_id"]: e for e in state.evidence}
        changes: list[dict[str, Any]] = []
        notes: list[str] = []
        memo: dict[str, Any] = {}
        degraded = False
        for cand in candidates:
            cited = by_dim.get(cand["dimension"], {}).get("evidence_ids", [])
            shown = [known[i] for i in cited if i in known][:20]

            async def call(cand: dict[str, Any] = cand, shown: list[Any] = shown) -> Any:
                found = await self.ctx.clients.ideation.suggest_changes(
                    run_id=self.ctx.run_id,
                    idea_text=state.idea_text,
                    dimension=cand["dimension"],
                    current=cand["from"],
                    to=cand["to"],
                    evidence=shown,
                    profile=state.profile,
                )
                return [c.model_dump(mode="json") for c in found]

            try:
                out = await self._step(
                    state,
                    "suggest_changes",
                    tool="m8.suggest_changes",
                    inputs={"idea": _norm(state.idea_text), "delta": cand, "evidence": cited},
                    call=call,
                    timeout_s=self.t.llm,
                )
            except BudgetExceeded:
                raise
            except DomainError as exc:  # suggestions are a bonus: the verdict stands without them
                degraded = True
                notes.append(f"could not suggest a change for {cand['dimension']} ({_why(exc)})")
                if isinstance(exc, OUTAGE_ERRORS):  # the service is down: do not try the rest
                    notes.append("the remaining change suggestions were skipped")
                    break
                continue
            memo.update(out.memo_update)
            if out.value:
                changes.append(
                    {**out.value[0], **{k: cand[k] for k in ("from", "to", "new_verdict")}}
                )
        update: Update = {"changes": changes, "notes": notes, "memo": memo}
        if degraded:
            update["degraded"] = True
        return update

    # ---- CARD ----------------------------------------------------------------------------------
    async def card(self, state: ValidateState) -> Update:
        if state.cache_hit and state.cached_card:
            hit = {**state.cached_card, "cache_hit": True, "run_id": self.ctx.run_id}
            return await self._finish(state, hit, RunStatus.SUCCEEDED)
        status = state.status if state.stopped else RunStatus.SUCCEEDED
        cited = {e for s in state.scores for e in s.get("evidence_ids", [])}
        evidence = {e["evidence_id"]: e for e in state.evidence if e["evidence_id"] in cited}
        removed = set(state.removed_claims)
        defs = {c["claim_id"]: c for c in state.claim_defs}
        settled = state.verdict is not None and state.verdict_final and not state.stopped
        card: dict[str, Any] = {
            **(state.verdict if settled and state.verdict else {"verdict": None}),
            "run_id": self.ctx.run_id,
            "claims": [
                {
                    **{k: v for k, v in defs.get(r["claim_id"], {}).items() if k != "idea"},
                    **r,
                    "removed": r["claim_id"] in removed,
                }
                for r in state.claim_results
            ],
            "challenge_log": [
                {"claim_id": r["claim_id"], "outcome": "removed", "reason": r["reason"]}
                for r in state.claim_results
                if r["claim_id"] in removed
            ],
            "cache_hit": False,
            "evidence": evidence,
            "notes": list(state.notes),
            "degraded": state.degraded,
            "partial": not settled,
            "needs_input": list(state.missing_inputs),
            # retrieved but not cited: shown as "what we found", never counted as evidence
            "related": builders.related_items(state.evidence, cited),
        }
        if state.missing_inputs:
            card["missing"] = list(state.missing_inputs)
        if settled and state.scores:
            causes = builders.abstention_causes(state.scores, state.claim_results)
            if causes:
                card["abstention_causes"] = causes
                if card.get("verdict") == "INSUFFICIENT_EVIDENCE":
                    # the engine only knows "a score is null"; say why, per dimension, and keep
                    # what it knows better than we do: a failed evidence gate, a low confidence
                    card["engine_reasons"] = card.get("reasons")
                    reasons, missing = builders.explain_abstentions(causes)
                    card["reasons"] = [
                        *builders.engine_lines(card.get("reasons"), "abstained (no evidence)"),
                        *reasons,
                    ]
                    card["missing"] = [
                        *builders.engine_lines(card.get("missing"), "evidence for "),
                        *missing,
                    ]
        if settled:
            card["changes"] = list(state.changes)
            card["verdict_input"] = state.verdict_input
            if state.whatif is not None:
                card["base_version"] = state.whatif["base_version"]
                card["change_note"] = state.change_note
                card["diff"] = builders.build_diff(state.base_card or {}, card)
        if state.stopped:
            card["stop_reason"] = state.stop_reason
            card["error"] = state.error
            card["scores"] = state.scores
        extra: Update = {}
        if state.whatif is not None and settled and status is RunStatus.SUCCEEDED:
            await self._save_version(state, card)  # no card is shown unless it is stored
        saved = None
        # a what-if version needs its verdict row too: History and Compare read verdict rows, and
        # a version with only a card shows "No verdict yet" (found in the browser, 2026-12-05)
        if settled and status is RunStatus.SUCCEEDED:
            saved = await self._store_verdict(state, card)
        if saved is not None:
            card["notes"].append(saved)
            extra["notes"] = [saved]
        if status is RunStatus.SUCCEEDED and not state.degraded and not state.overrides:
            if (reason := _key_mismatch(card, state)) is not None and settled:
                note = f"verdict not cached: {reason}"
                card["notes"].append(note)
                extra["notes"] = [*extra.get("notes", []), note]
            elif any(isinstance(sc, dict) and sc.get("fallback") for sc in state.scores):
                # the cache key names the configured scorer: another model's answer must not be
                # served as its result (issue #285)
                note = "verdict not cached: a fallback model answered, not the configured one"
                card["notes"].append(note)
                extra["notes"] = [*extra.get("notes", []), note]
            else:
                await self._store_in_cache(state, card)
        return {**await self._finish(state, card, status), **extra}

    async def _store_verdict(self, state: ValidateState, card: dict[str, Any]) -> str | None:
        """Save a first validation in M2 (verdict rows plus the whole card on the idea version).

        Returns a note when it could not be saved: the verdict is still real and is shown, but
        History, Compare, Challenge and what-if will not find it, and the user is told so.
        """
        version = (state.profile or {}).get("version")
        if state.verdict is None or not isinstance(version, int):
            return None

        # Not a metered step: the card node cannot raise a budget stop (the verdict is already
        # decided and must be shown), and a failed save is told to the user in a note.
        try:
            await self.ctx.clients.profile.store_verdict(
                user_id=state.user_id,
                idea_id=state.idea_id,
                version=state.idea_version,
                profile_version=version,
                verdict=state.verdict,
                card=card,
            )
        except DomainError as exc:
            return f"verdict not saved to your history ({_why(exc)})"
        return None

    async def _save_version(self, state: ValidateState, card: dict[str, Any]) -> None:
        """What-if: write text, note and card as the next version in ONE idempotent M2 call."""
        spec = state.whatif or {}
        profile = self.ctx.clients.profile

        async def call() -> Any:
            try:
                created = await profile.put_idea_version(
                    user_id=state.user_id,
                    idea_id=state.idea_id,
                    version=state.idea_version,
                    text=state.idea_text,
                    change_note=state.change_note or "",
                    card=card,
                    idempotency_key=self.ctx.run_id,
                    base_version=int(spec["base_version"]),
                )
            except Conflict as exc:
                raise Conflict(
                    f"{state.idea_id} has a newer version than v{spec['base_version']}, "
                    "or another change is already in progress"
                ) from exc
            return {"created": created}

        await self._step(
            state,
            "whatif_save",
            tool="m2.put_idea_version",
            inputs={"idea_id": state.idea_id, "version": state.idea_version},
            call=call,
            timeout_s=self.t.profile,
            memoise=False,
        )

    async def _store_in_cache(self, state: ValidateState, card: dict[str, Any]) -> None:
        answered = any(v is not None for v in state.answers.values())
        if not state.cache_key or answered or card["partial"]:
            return
        key = state.cache_key

        async def put() -> Any:
            await self.ctx.clients.profile.put_cached_verdict(key, card, self.ctx.verdict_ttl_s)
            return {"stored": True}

        try:
            await self._step(
                state,
                "cache_store",
                tool="m2.cache_put",
                inputs={"key": key},
                call=put,
                timeout_s=self.t.cache,
            )
        except (BudgetExceeded, DomainError):  # losing a cache write loses nothing but speed
            return

    async def _finish(
        self, state: ValidateState, card: dict[str, Any], status: RunStatus
    ) -> Update:
        if card.get("verdict") is not None:
            await self.ctx.emitter.emit("verdict", **card)
        if status is RunStatus.SUCCEEDED:
            await self.ctx.emitter.emit("run_completed", status="succeeded")
        elif status is RunStatus.BUDGET_STOPPED:
            await self.ctx.emitter.emit("budget_stopped", reason=state.stop_reason)
        else:
            await self.ctx.emitter.emit("run_failed", status="failed", reason=state.error)
        return {"card": card, "status": status}


def _valid_cached_card(card: Any) -> bool:
    """A cache entry must be a complete card whose verdict parses; anything else is a miss."""
    if not isinstance(card, dict) or not card:
        return False
    if card.get("partial") or card.get("degraded"):
        return False
    try:
        Verdict.model_validate({k: v for k, v in card.items() if k in Verdict.model_fields})
    except ValidationError:
        return False
    return True


def _key_mismatch(card: dict[str, Any], state: ValidateState) -> str | None:
    """Why a card may not be stored under / served for this run's cache key, or ``None``."""
    if card.get("idea_id") != state.idea_id:
        return "idea_id differs from the cache key"
    if card.get("version") != state.idea_version:
        return "idea version differs from the cache key"
    if card.get("versions") != state.versions:
        return "engine/rubric/weights versions differ from the cache key"
    return None


__all__ = ["Node", "UnknownSpec", "ValidateNodes"]

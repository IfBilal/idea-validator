"""Hosted-LLM proxy (ADR-003): the only way any module reaches a model provider.

The provider host comes from ``config/llm.yaml`` and must be on the fetch allow-list. Calls go
through the same URL policy (SSRF guard, pinned address) as every fetch. The API key lives only
in this process's environment and is sent only to that provider. Prompts, completions and keys
are never logged. Spend is capped per run: a pre-flight check refuses calls that cannot fit, the
actual cost is charged afterwards, and a run that went over is stopped.
"""

import asyncio
import json
import re
from collections import deque
from collections.abc import Awaitable, Callable, Mapping
from decimal import Decimal
from typing import Any, Protocol

from common.errors import (
    BudgetExceeded,
    DomainError,
    RateLimited,
    UpstreamError,
    UpstreamTimeout,
    ValidationFailed,
)
from common.logging import get_logger
from common.tracing import Tracer

from ..config_llm import Alias, LlmConfig
from ..models.llm import LlmRequest, LlmResponse
from .fetcher import RawResponse
from .url_policy import CheckedUrl, UrlPolicy

MAX_RETRIES = 2
BACKOFF_S = 0.5
# the whole chain (every entry, every in-entry retry) must end before the caller gives up: M10 waits
# 180 s for M5 (scorer LLM_TIMEOUT_S), so a fallback answer after that would be thrown away
CHAIN_BUDGET_S = 150.0
MIN_ATTEMPT_S = 10.0
FAILURE_COOLDOWN_S = 20.0  # a failing provider is skipped for this long (not a rate limit)
RETRY_STATUSES = frozenset({500, 502, 503, 504})
# A provider 429 with a short retry-after is waited out (a free tier's token-per-minute limit is hit
# when several scorers run at once); a longer one is the caller's call and is passed on at once.
RATE_WAIT_MAX_S = 20
MAX_RATE_WAITS = 3
REPLY_TOKENS_LOW_EFFORT = 400  # typical reply of a reasoning model asked for low effort
PACE_WINDOW_S = 60.0
PACE_MAX_WAIT_S = 240.0  # a call that would wait longer is refused as rate limited
# with another provider still to try, queueing for a full token window only eats the chain budget
PACE_YIELD_WAIT_S = 15.0
MAX_REPLY_BYTES = 2_000_000
MAX_COUNT = 10_000_000
MILLION = Decimal(1_000_000)
log = get_logger("tools.llm")


_CODE = re.compile(r"[a-z][a-z0-9_]{0,39}")


def _provider_code(body: bytes) -> str | None:
    """The provider's short error code (an enum such as ``json_validate_failed``), nothing else: the
    message and the failed generation can hold the prompt or key fragments and are never echoed."""
    try:
        code = json.loads(body).get("error", {}).get("code")
    except (ValueError, AttributeError):
        return None
    return code if isinstance(code, str) and _CODE.fullmatch(code) else None


class Poster(Protocol):
    async def post(
        self,
        checked: CheckedUrl,
        headers: dict[str, str],
        body: bytes,
        timeout_s: float,
        max_bytes: int,
    ) -> RawResponse: ...


class LlmMetrics(Protocol):
    def usage(self, alias: str, tokens_in: int, tokens_out: int, cost_usd: float) -> None: ...


class LlmBudget:
    """Per-run token and cost caps (the orchestrator enforces the exact per-kind budgets)."""

    def __init__(self, max_tokens: int, max_cost_usd: Decimal) -> None:
        self._max_tokens, self._max_cost = max_tokens, max_cost_usd
        self._used: dict[str, tuple[int, Decimal]] = {}

    def preflight(self, run_id: str, worst_case_cost: Decimal) -> None:
        tokens, cost = self._used.get(run_id, (0, Decimal(0)))
        if tokens >= self._max_tokens or cost + worst_case_cost > self._max_cost:
            raise BudgetExceeded(
                "the LLM budget of this run does not allow another call",
                {"max_tokens": self._max_tokens, "max_cost_usd": float(self._max_cost)},
            )

    def used(self, run_id: str) -> tuple[int, Decimal]:
        """Tokens and cost charged to the run so far (the orchestrator mirrors them)."""
        return self._used.get(run_id, (0, Decimal(0)))

    def charge(self, run_id: str, tokens: int, cost: Decimal) -> None:
        used_tokens, used_cost = self._used.get(run_id, (0, Decimal(0)))
        total_tokens, total_cost = used_tokens + tokens, used_cost + cost
        self._used[run_id] = (total_tokens, total_cost)
        if total_tokens > self._max_tokens or total_cost > self._max_cost:
            raise BudgetExceeded(
                "the LLM budget of this run is used up",
                {"max_tokens": self._max_tokens, "max_cost_usd": float(self._max_cost)},
            )


class TokenPacer:
    """Sliding one-minute window of tokens sent to a provider with a tokens-per-minute cap.

    ``acquire`` waits until the call fits under the cap, so concurrent scorers queue here instead of
    all hitting the provider's 429. A call larger than the whole cap goes through alone (the
    provider decides); a wait longer than PACE_MAX_WAIT_S raises RateLimited.
    """

    def __init__(
        self, limit: int, sleep: Callable[[float], Awaitable[None]], clock: Callable[[], float]
    ) -> None:
        self._limit, self._sleep, self._clock = limit, sleep, clock
        self._sent: deque[list[float]] = deque()  # [time, tokens]

    async def acquire(self, tokens: int, max_wait: float | None = None) -> list[float]:
        limit_s = PACE_MAX_WAIT_S if max_wait is None else max_wait
        waited = 0.0
        while True:
            now = self._clock()
            while self._sent and now - self._sent[0][0] >= PACE_WINDOW_S:
                self._sent.popleft()
            used = sum(n for _, n in self._sent)
            if not self._sent or used + tokens <= self._limit:
                entry = [now, float(tokens)]
                self._sent.append(entry)
                return entry
            wait = max(0.5, PACE_WINDOW_S - (now - self._sent[0][0]))
            waited += wait
            if waited > limit_s:
                raise RateLimited(
                    "the token budget of the model provider is used up for now",
                    {"retry_after": int(wait) + 1},
                )
            await self._sleep(wait)

    @staticmethod
    def settle(entry: list[float], actual_tokens: int) -> None:
        """Replace the reservation (prompt estimate + output cap) with the reported usage."""
        entry[1] = float(actual_tokens)


def _estimate(text_bytes: int) -> int:
    """Upper bound on tokens: one per UTF-8 byte (CJK/emoji approach it; English is ~4x less).

    It only feeds the pre-flight refusal and the fallback when a provider reports no usage, so
    overestimating fails closed; the exact usage the provider reports is what gets charged.
    """
    return max(1, text_bytes)


# provider answers that a different provider can fix: bad key, retired model, timeout, rate limit
FALLBACK_STATUSES = frozenset({401, 403, 404, 408, 429})


def _our_fault(exc: DomainError) -> bool:
    """A 4xx other than those above says our request is wrong (400, 413, 422)."""
    status = (exc.details or {}).get("status") if isinstance(exc, UpstreamError) else None
    return isinstance(status, int) and 400 <= status < 500 and status not in FALLBACK_STATUSES


def _sent_max_tokens(alias: Alias, req: LlmRequest) -> int:
    """The completion cap the provider is sent: a reasoning alias raises the caller's cap."""
    return max(req.max_tokens, alias.min_completion_tokens or 0)


def _count(value: Any, fallback: int) -> int:
    ok = isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_COUNT
    return int(value) if ok else fallback


def _cost(alias: Alias, tokens_in: int, tokens_out: int) -> Decimal:
    price_in, price_out = (
        Decimal(str(alias.price_in_per_mtok)),
        Decimal(str(alias.price_out_per_mtok)),
    )
    return (tokens_in * price_in + tokens_out * price_out) / MILLION


class LlmService:
    def __init__(
        self,
        *,
        config: LlmConfig,
        policy: UrlPolicy,
        poster: Poster,
        keys: Mapping[str, str],
        budget: LlmBudget,
        sleep: Callable[[float], Awaitable[None]],
        clock: Callable[[], float],
        metrics: LlmMetrics | None = None,
        tracer: Tracer | None = None,
    ) -> None:
        self._config, self._policy, self._poster, self._keys = config, policy, poster, keys
        self._budget, self._sleep, self._clock, self._metrics = budget, sleep, clock, metrics
        self._tracer = tracer
        self._pacers: dict[str, TokenPacer] = {}
        self._rpm_pacers: dict[str, TokenPacer] = {}
        self._sems: dict[str, asyncio.Semaphore] = {}
        self._cooldown: dict[str, float] = {}  # alias -> clock time before which it is skipped

    def _pacer(self, name: str, alias: Alias) -> TokenPacer | None:
        if alias.tokens_per_minute is None:
            return None
        if name not in self._pacers:
            self._pacers[name] = TokenPacer(alias.tokens_per_minute, self._sleep, self._clock)
        return self._pacers[name]

    def _rpm_pacer(self, name: str, alias: Alias) -> TokenPacer | None:
        """The same sliding window, counting one unit per request."""
        if alias.requests_per_minute is None:
            return None
        if name not in self._rpm_pacers:
            self._rpm_pacers[name] = TokenPacer(alias.requests_per_minute, self._sleep, self._clock)
        return self._rpm_pacers[name]

    def spend(self, run_id: str) -> tuple[int, Decimal]:
        return self._budget.used(run_id)

    def availability(self) -> int:
        """Seconds until any model alias may be tried again (0: one can be tried now).

        shortcut: asks about every configured alias, so it refuses a run only when all of them are
        cooling; per-alias preflight needs the orchestrator to name the alias it will use.

        Only what M5 has learned from refusals (a daily cap or a rate limit): a fresh process
        knows nothing and says 0.
        """
        usable = [name for name in self._config.aliases if self._has_key(name)]
        return int(min((self._cooling(name) for name in usable), default=0.0))

    def _cooling(self, name: str) -> float:
        """Seconds until an alias may be tried again (0: now)."""
        if name not in self._cooldown:
            return 0.0
        return max(0.0, self._cooldown[name] - self._clock())

    def _cool(self, name: str, exc: DomainError) -> None:
        if isinstance(exc, RateLimited):
            details = exc.details or {}
            wait = float(details.get("retry_after") or 30)
            if details.get("daily_cap"):
                wait = max(wait, 86400.0)  # a daily cap does not clear by waiting a minute
        else:
            wait = FAILURE_COOLDOWN_S
        self._cooldown[name] = self._clock() + wait

    def _has_key(self, name: str) -> bool:
        entry = self._config.aliases.get(name)
        return entry is not None and bool(self._keys.get(entry.api_key_env))

    async def _chain(self, req: LlmRequest) -> LlmResponse:
        """Try the alias, then its fallbacks in order, one attempt each (issue #285).

        A fallback is used when the provider rate-limits us, is over its daily cap, times out,
        fails or is not configured. A refusal caused by our own request (validation, budget)
        is final: another provider would refuse it too, and walking on would spend quota.
        """
        alias = self._config.aliases.get(req.model)
        if alias is None:
            raise ValidationFailed("unknown model alias", {"alias": req.model})
        wanted = [req.model, *(alias.fallback if req.allow_fallback else [])]
        # an optional provider without a key is not part of the chain: no call, no cooldown, and it
        # must not count as the "last" entry, or a chain ending in one never tries a cooling alias
        chain = [name for name in wanted if self._has_key(name)]
        for name in wanted:
            if name not in chain:
                log.info("llm_skip_no_key", alias=name)
        if not chain:
            raise UpstreamError("model alias is not configured", {"alias": req.model})
        # a chain of one has no one to fall back to: no deadline, the in-entry timeouts apply
        deadline = self._clock() + CHAIN_BUDGET_S if len(chain) > 1 else None
        last: DomainError | None = None
        for position, name in enumerate(chain):
            if self._cooling(name) > 0 and position < len(chain) - 1:
                log.info("llm_skip_cooling", alias=name, wait_s=round(self._cooling(name), 1))
                continue  # known to be refusing: do not spend a call on it
            try:
                if position and deadline is not None and self._clock() >= deadline - MIN_ATTEMPT_S:
                    break  # not enough time left for another attempt: do not start one
                more = position < len(chain) - 1
                out = await self._complete(
                    req.model_copy(update={"model": name}),
                    deadline,
                    PACE_YIELD_WAIT_S if more else None,
                )
            except (RateLimited, UpstreamError, UpstreamTimeout) as exc:
                if _our_fault(exc):
                    raise  # another provider would refuse the same request: keep the quota
                last = exc
                self._cool(name, exc)
                nxt = chain[position + 1] if position + 1 < len(chain) else None
                log.warning(
                    "llm_fallback", alias=name, next=nxt, reason=type(exc).__name__,
                    agent=req.agent, run_id=req.run_id,
                )  # fmt: skip
                if self._metrics is not None and hasattr(self._metrics, "fallback"):
                    self._metrics.fallback(name, type(exc).__name__)
                continue
            out = out.model_copy(
                update={"alias": name, "fallback_from": req.model if name != req.model else None}
            )
            return out
        if last is None:
            raise UpstreamTimeout("the model providers did not answer within the chain budget")
        raise last

    async def complete(self, req: LlmRequest) -> LlmResponse:
        if self._tracer is None:
            return await self._chain(req)
        # the record keeps sizes and cost only: prompts and completions never go into a trace
        summary = {"alias": req.model, "messages": len(req.messages), "output_cap": req.max_tokens}
        with self._tracer.span(req.agent, "llm_call", run_id=req.run_id, input=summary) as span:
            out = await self._chain(req)
            span.model = out.model
            span.set_usage(
                tokens_in=out.tokens_in, tokens_out=out.tokens_out, cost_usd=float(out.cost_usd)
            )
            return out

    async def _complete(
        self, req: LlmRequest, deadline: float | None = None, pace_wait: float | None = None
    ) -> LlmResponse:
        alias = self._config.aliases.get(req.model)
        if alias is None:
            raise ValidationFailed("unknown model alias", {"alias": req.model})
        key = self._keys.get(alias.api_key_env)
        if not key:
            raise UpstreamError("model alias is not configured", {"alias": req.model})

        est_in = _estimate(sum(len(m.content.encode()) for m in req.messages))
        sent = _sent_max_tokens(
            alias, req
        )  # what the call really asks for, not what the caller did
        self._budget.preflight(req.run_id, _cost(alias, est_in, sent))

        checked = await self._policy.check(f"{alias.base_url.rstrip('/')}/chat/completions")
        body = json.dumps(self._body(alias, req)).encode()
        headers = {"authorization": f"Bearer {key}", "content-type": "application/json"}
        pacer = self._pacer(req.model, alias)
        reservation = None
        if pacer:
            # English is ~4 bytes per token; with reasoning_effort set the reply stays far below the
            # cap, so reserve a typical reply, not the cap. The real usage replaces it afterwards.
            reply_tokens = REPLY_TOKENS_LOW_EFFORT if alias.reasoning_effort else sent
            reservation = await pacer.acquire(est_in // 4 + min(reply_tokens, sent), pace_wait)
        started = self._clock()
        if alias.max_concurrency:
            sem = self._sems.setdefault(req.model, asyncio.Semaphore(alias.max_concurrency))
            async with sem:
                raw = await self._send_with_retries(
                    checked, headers, body, alias, req.model, deadline
                )
        else:
            raw = await self._send_with_retries(checked, headers, body, alias, req.model, deadline)
        latency_ms = int((self._clock() - started) * 1000)

        content, usage = self._parse(raw)
        tokens_in = _count(usage.get("prompt_tokens"), est_in)
        tokens_out = _count(usage.get("completion_tokens"), _estimate(len(content.encode())))
        cost = _cost(alias, tokens_in, tokens_out)
        if reservation is not None:
            TokenPacer.settle(reservation, tokens_in + tokens_out)
        log.info(
            "llm_call", alias=req.model, agent=req.agent, run_id=req.run_id,
            tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=float(cost), latency_ms=latency_ms,
        )  # fmt: skip
        if self._metrics:
            self._metrics.usage(req.model, tokens_in, tokens_out, float(cost))
        self._budget.charge(req.run_id, tokens_in + tokens_out, cost)
        return LlmResponse(
            content=content, tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=cost,
            latency_ms=latency_ms, provider=alias.provider, model=alias.model,
        )  # fmt: skip

    @staticmethod
    def _body(alias: Alias, req: LlmRequest) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": alias.model,
            "messages": [m.model_dump() for m in req.messages],
            "max_tokens": _sent_max_tokens(alias, req),
            "temperature": req.temperature,
        }
        if alias.reasoning_effort:
            body["reasoning_effort"] = alias.reasoning_effort
        if req.response_format == "json":
            body["response_format"] = {"type": "json_object"}
        return body

    async def _send_with_retries(
        self,
        checked: CheckedUrl,
        headers: dict[str, str],
        body: bytes,
        alias: Alias,
        name: str,
        deadline: float | None = None,
    ) -> RawResponse:
        attempt = rate_waits = 0
        while attempt <= MAX_RETRIES:
            last = attempt == MAX_RETRIES
            if rpm := self._rpm_pacer(name, alias):
                await rpm.acquire(1)  # every provider request counts, retries included
            timeout = alias.timeout_s
            if deadline is not None:
                remaining = deadline - self._clock()
                if remaining <= 0:
                    raise UpstreamTimeout("the chain budget is used up")
                timeout = min(timeout, remaining)
            try:
                raw = await self._poster.post(checked, headers, body, timeout, MAX_REPLY_BYTES)
            except (UpstreamTimeout, UpstreamError):
                if last:
                    raise
                await self._sleep(BACKOFF_S * 2**attempt)
                attempt += 1
                continue
            if raw.status in RETRY_STATUSES:
                if last:
                    raise UpstreamError("the model provider keeps failing", {"status": raw.status})
                await self._sleep(BACKOFF_S * 2**attempt)
                attempt += 1
                continue
            if raw.status == 429 and b"PerDay" in raw.body:
                # a daily cap does not clear by waiting: stop at once so a batch can stop too
                raise RateLimited(
                    "the model provider's daily request cap is used up",
                    {"retry_after": 86400, "daily_cap": True},
                )
            if raw.status == 429:
                after = raw.headers.get("retry-after", "")
                if (
                    after.isdigit()
                    and int(after) <= RATE_WAIT_MAX_S
                    and rate_waits < MAX_RATE_WAITS
                ):
                    rate_waits += 1
                    await self._sleep(float(int(after)))
                    continue
                raise RateLimited(
                    "the model provider is rate limiting us",
                    {"retry_after": int(after) if after.isdigit() else 30},
                )
            if not 200 <= raw.status < 300:
                # never echo the provider's body: it can contain key fragments or the prompt
                details: dict[str, Any] = {"status": raw.status}
                note = ""
                if code := _provider_code(raw.body):
                    details["provider_code"] = code
                    note = f" ({code})"  # the trace line of every caller then names the cause
                raise UpstreamError(f"the model provider rejected the request{note}", details)
            return raw
        raise UpstreamError("the model provider could not be reached")  # pragma: no cover

    @staticmethod
    def _parse(raw: RawResponse) -> tuple[str, dict[str, Any]]:
        try:
            payload = json.loads(raw.body)
        except ValueError as exc:
            raise UpstreamError("the model provider returned invalid JSON") from exc
        choices = payload.get("choices") if isinstance(payload, dict) else None
        first = choices[0] if isinstance(choices, list) and choices else None
        message = first.get("message") if isinstance(first, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise UpstreamError("the model provider returned an unexpected response")
        usage = payload.get("usage")
        return content, usage if isinstance(usage, dict) else {}

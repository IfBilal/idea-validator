import json
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from common.errors import (
    BudgetExceeded,
    Forbidden,
    RateLimited,
    UpstreamError,
    UpstreamTimeout,
    ValidationFailed,
)
from common.schemas.trace import TraceRecord
from common.tracing import Tracer
from svc_tools.config_llm import LlmConfig, parse_llm_config
from svc_tools.models.llm import LlmRequest
from svc_tools.services.fetcher import RawResponse
from svc_tools.services.llm import LlmBudget, LlmService
from svc_tools.services.url_policy import CheckedUrl, UrlPolicy

PUBLIC = "104.18.0.1"
KEY = "gsk_live_SUPER_SECRET_KEY_123"
ALLOW = ["api.groq.com", "api.openai.com"]
CONFIG = parse_llm_config(
    {
        "aliases": {
            "hosted-default": {
                "provider": "groq",
                "base_url": "https://api.groq.com/openai/v1",
                "model": "llama-3.3-70b",
                "api_key_env": "GROQ_API_KEY",
                "price_in_per_mtok": 0.5,
                "price_out_per_mtok": 1.5,
            },
            "hosted-cheap": {
                "provider": "openai",
                "base_url": "https://api.openai.com/v1",
                "model": "small",
                "api_key_env": "OPENAI_API_KEY",
                "price_in_per_mtok": 0.1,
                "price_out_per_mtok": 0.4,
            },
        }
    },
    ALLOW,
)


class Resolver:
    def __init__(self, address: str = PUBLIC) -> None:
        self.address = address

    async def resolve(self, host: str) -> list[str]:
        return [self.address]


class FakePoster:
    def __init__(self, *responses: RawResponse | Exception) -> None:
        self.script = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def post(
        self,
        checked: CheckedUrl,
        headers: dict[str, str],
        body: bytes,
        timeout_s: float,
        max_bytes: int,
    ) -> RawResponse:
        self.calls.append(
            {"host": checked.host, "path": checked.path_and_query, "headers": headers,
             "body": json.loads(body), "timeout": timeout_s}
        )  # fmt: skip
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        return item


def reply(
    content: Any = '{"score": 3}',
    usage: dict[str, Any] | None = None,
    status: int = 200,
    raw: bytes | None = None,
) -> RawResponse:
    body = raw
    if body is None:
        payload: dict[str, Any] = {
            "choices": [{"message": {"role": "assistant", "content": content}}]
        }
        payload["usage"] = (
            {"prompt_tokens": 1000, "completion_tokens": 500} if usage is None else usage
        )
        body = json.dumps(payload).encode()
    return RawResponse(status, {"content-type": "application/json"}, body, False)


def request(**changes: Any) -> LlmRequest:
    base: dict[str, Any] = {
        "run_id": "run_1",
        "agent": "scorer",
        "model": "hosted-default",
        "messages": [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hi"}],
    }
    return LlmRequest.model_validate({**base, **changes})


def build(
    poster: FakePoster,
    keys: dict[str, str] | None = None,
    budget: LlmBudget | None = None,
    config: LlmConfig = CONFIG,
    resolver: Resolver | None = None,
    sleeps: list[float] | None = None,
    clock: list[float] | None = None,
    tracer: Tracer | None = None,
) -> LlmService:
    ticks = clock if clock is not None else [100.0, 100.25]
    sleeps = sleeps if sleeps is not None else []

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    def now() -> float:
        return ticks.pop(0) if len(ticks) > 1 else ticks[0]

    return LlmService(
        config=config,
        policy=UrlPolicy(ALLOW, resolver or Resolver()),
        poster=poster,
        keys={"GROQ_API_KEY": KEY, "OPENAI_API_KEY": "sk-other"} if keys is None else keys,
        budget=budget or LlmBudget(max_tokens=60_000, max_cost_usd=Decimal("0.25")),
        sleep=sleep,
        clock=now,
        tracer=tracer,
    )


# ---- the happy path
async def test_a_completion_returns_content_usage_cost_and_the_real_model() -> None:
    poster = FakePoster(reply('{"score": 4}'))
    out = await build(poster).complete(request())
    assert out.content == '{"score": 4}'
    assert (out.tokens_in, out.tokens_out) == (1000, 500)
    assert out.cost_usd == Decimal("0.00125")  # 1000*0.5/1e6 + 500*1.5/1e6
    assert (out.provider, out.model) == ("groq", "llama-3.3-70b")
    assert out.latency_ms == 250


async def test_the_provider_receives_the_key_a_pinned_path_and_an_openai_body() -> None:
    poster = FakePoster(reply())
    await build(poster).complete(request(max_tokens=300, temperature=0.2, response_format="json"))
    (call,) = poster.calls
    assert (call["host"], call["path"]) == ("api.groq.com", "/openai/v1/chat/completions")
    assert call["headers"]["authorization"] == f"Bearer {KEY}"
    assert call["body"] == {
        "model": "llama-3.3-70b",
        "messages": [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hi"}],
        "max_tokens": 300,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }


async def test_a_configured_reasoning_effort_is_sent_and_otherwise_omitted() -> None:
    low = parse_llm_config(
        {
            "aliases": {
                "fast": {**CONFIG.aliases["hosted-default"].model_dump(), "reasoning_effort": "low"}
            }
        },
        ALLOW,
    )
    poster = FakePoster(reply())
    await build(poster, config=low).complete(request(model="fast"))
    assert poster.calls[0]["body"]["reasoning_effort"] == "low"
    plain = FakePoster(reply())
    await build(plain).complete(request())
    assert "reasoning_effort" not in plain.calls[0]["body"]


async def test_text_format_sends_no_response_format() -> None:
    poster = FakePoster(reply("hello"))
    await build(poster).complete(request(response_format="text"))
    assert "response_format" not in poster.calls[0]["body"]


async def test_aliases_route_to_their_own_provider_and_key() -> None:
    poster = FakePoster(reply())
    await build(poster).complete(request(model="hosted-cheap"))
    (call,) = poster.calls
    assert call["host"] == "api.openai.com"
    assert call["headers"]["authorization"] == "Bearer sk-other"


# ---- request validation (boundary values)
@pytest.mark.parametrize(
    ("value", "ok"), [(0, False), (1, True), (4096, True), (4097, False), (-1, False)]
)
def test_max_tokens_bounds(value: int, ok: bool) -> None:
    if ok:
        assert request(max_tokens=value).max_tokens == value
    else:
        with pytest.raises(ValidationError):
            request(max_tokens=value)


@pytest.mark.parametrize(("value", "ok"), [(0, True), (2, True), (-0.1, False), (2.1, False)])
def test_temperature_bounds(value: float, ok: bool) -> None:
    if ok:
        assert request(temperature=value).temperature == value
    else:
        with pytest.raises(ValidationError):
            request(temperature=value)


@pytest.mark.parametrize(
    "bad",
    [
        {"messages": []},
        {"messages": [{"role": "tool", "content": "x"}]},
        {"messages": [{"role": "user", "content": ""}]},
        {"messages": [{"role": "user", "content": "x" * 50_001}]},
        {"messages": [{"role": "user", "content": "x"}] * 51},
        {"run_id": ""},
        {"run_id": None},
        {"agent": ""},
        {"response_format": "xml"},
        {"stream": True},
        {"unknown": 1},
    ],
)
def test_invalid_requests_are_rejected(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        request(**bad)


def test_message_content_at_the_limit_is_accepted() -> None:
    assert request(messages=[{"role": "user", "content": "x" * 50_000}])


async def test_an_unknown_alias_is_a_validation_error() -> None:
    with pytest.raises(ValidationFailed, match="alias"):
        await build(FakePoster(reply())).complete(request(model="gpt-whatever"))


async def test_an_alias_without_a_configured_key_is_unavailable_not_a_crash() -> None:
    with pytest.raises(UpstreamError, match="not configured"):
        await build(FakePoster(reply()), keys={}).complete(request())


# ---- configuration is validated at load time
def alias(url: str) -> dict[str, Any]:
    return {
        "provider": "p", "base_url": url, "model": "m", "api_key_env": "KEY_NAME",
        "price_in_per_mtok": 0, "price_out_per_mtok": 0,
    }  # fmt: skip


def test_an_alias_pointing_outside_the_allow_list_refuses_to_load() -> None:
    bad = {"aliases": {"x": alias("https://evil.example/v1")}}
    with pytest.raises(ValueError, match="allow-list"):
        parse_llm_config(bad, ALLOW)


@pytest.mark.parametrize(
    "url",
    ["http://api.groq.com/v1", "https://api.groq.com:8443/v1", "https://user@api.groq.com/v1"],
)
def test_provider_urls_must_be_plain_https(url: str) -> None:
    bad = {"aliases": {"x": alias(url)}}
    with pytest.raises(ValueError):
        parse_llm_config(bad, ALLOW)


def test_prices_must_not_be_negative() -> None:
    bad = {"aliases": {"x": {**alias("https://api.groq.com/v1"), "price_in_per_mtok": -1}}}
    with pytest.raises(ValueError):
        parse_llm_config(bad, ALLOW)


def test_the_committed_config_loads_against_the_committed_allow_list() -> None:
    from pathlib import Path

    import yaml

    root = Path(__file__).resolve().parents[4] / "config"
    sources = yaml.safe_load((root / "sources.yaml").read_text())
    config = parse_llm_config(
        yaml.safe_load((root / "llm.yaml").read_text()), sources["allow_list"]
    )
    assert {"hosted-default", "hosted-cheap"} <= set(config.aliases)


# ---- cost arithmetic
@pytest.mark.parametrize(
    ("usage", "cost"),
    [
        ({"prompt_tokens": 0, "completion_tokens": 0}, "0"),
        ({"prompt_tokens": 1, "completion_tokens": 0}, "0.0000005"),
        ({"prompt_tokens": 0, "completion_tokens": 1}, "0.0000015"),
        ({"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}, "2"),
    ],
)
async def test_cost_is_exact_decimal_arithmetic(usage: dict[str, int], cost: str) -> None:
    big = LlmBudget(max_tokens=100_000_000, max_cost_usd=Decimal(100))
    out = await build(FakePoster(reply(usage=usage)), budget=big).complete(request())
    assert out.cost_usd == Decimal(cost)


async def test_missing_or_garbage_usage_is_estimated_not_trusted() -> None:
    for usage in ({}, {"prompt_tokens": -5, "completion_tokens": "x"}, {"prompt_tokens": 1e12}):
        out = await build(FakePoster(reply("abcdefgh" * 10, usage=usage))).complete(request())
        assert out.tokens_in >= 1 and out.tokens_out >= 1
        assert out.tokens_in < 10_000_000
        assert out.cost_usd >= 0


# ---- budgets: per run, pre-flight and after the call
async def test_the_token_budget_is_enforced_per_run_before_calling_the_provider() -> None:
    poster = FakePoster(reply(usage={"prompt_tokens": 400, "completion_tokens": 100}))
    service = build(poster, budget=LlmBudget(max_tokens=1_000, max_cost_usd=Decimal("1")))
    await service.complete(request())  # 500 used
    await service.complete(request())  # 1000 used
    calls = len(poster.calls)
    with pytest.raises(BudgetExceeded):
        await service.complete(request())
    assert len(poster.calls) == calls  # refused before any network call


async def test_the_cost_budget_is_enforced() -> None:
    poster = FakePoster(reply(usage={"prompt_tokens": 1_000_000, "completion_tokens": 0}))
    service = build(poster, budget=LlmBudget(max_tokens=10_000_000, max_cost_usd=Decimal("0.6")))
    await service.complete(request())  # costs 0.5
    with pytest.raises(BudgetExceeded):
        await service.complete(request())


async def test_a_call_whose_worst_case_cost_would_cross_the_cap_is_refused_up_front() -> None:
    poster = FakePoster(reply())
    service = build(poster, budget=LlmBudget(max_tokens=100_000, max_cost_usd=Decimal("0.0000001")))
    with pytest.raises(BudgetExceeded):
        await service.complete(request(max_tokens=4096))
    assert poster.calls == []


async def test_budgets_are_independent_per_run() -> None:
    service = build(
        FakePoster(reply(usage={"prompt_tokens": 600, "completion_tokens": 0})),
        budget=LlmBudget(max_tokens=1_000, max_cost_usd=Decimal("1")),
    )
    await service.complete(request(run_id="a"))  # a: 600
    await service.complete(request(run_id="b"))  # b: 600, unaffected by a
    with pytest.raises(BudgetExceeded):
        await service.complete(request(run_id="a"))  # a: 1200 > 1000
    with pytest.raises(BudgetExceeded):
        await service.complete(request(run_id="b"))  # b: 1200 > 1000


# ---- retries and provider failures
async def test_transient_provider_errors_are_retried_twice_with_backoff() -> None:
    sleeps: list[float] = []
    poster = FakePoster(reply(status=503, raw=b"x"), reply(status=502, raw=b"x"), reply())
    out = await build(poster, sleeps=sleeps).complete(request())
    assert out.content == '{"score": 3}'
    assert len(poster.calls) == 3
    assert len(sleeps) == 2 and sleeps[1] > sleeps[0]


async def test_persistent_failure_is_an_upstream_error_after_three_attempts() -> None:
    poster = FakePoster(reply(status=500, raw=b"boom"))
    with pytest.raises(UpstreamError):
        await build(poster).complete(request())
    assert len(poster.calls) == 3


async def test_timeouts_are_retried_then_reported() -> None:
    poster = FakePoster(UpstreamTimeout("slow"))
    with pytest.raises(UpstreamTimeout):
        await build(poster).complete(request())
    assert len(poster.calls) == 3


async def test_provider_rate_limiting_is_passed_on_with_retry_after() -> None:
    limited = RawResponse(429, {"retry-after": "42"}, b"", False)
    poster = FakePoster(limited)
    sleeps: list[float] = []
    with pytest.raises(RateLimited) as caught:
        await build(poster, sleeps=sleeps).complete(request())
    assert caught.value.details["retry_after"] == 42
    assert len(poster.calls) == 1 and sleeps == [], "a long wait is the caller's decision, not ours"


async def test_a_short_provider_rate_limit_is_waited_out_and_the_call_succeeds() -> None:
    """Free-tier token-per-minute limits: six scorers in parallel get a 429 with retry-after of a few s."""
    limited = RawResponse(429, {"retry-after": "3"}, b"", False)
    poster = FakePoster(limited, reply())
    sleeps: list[float] = []
    out = await build(poster, sleeps=sleeps).complete(request())
    assert out.content and len(poster.calls) == 2
    assert sleeps == [3.0], "it waited exactly what the provider asked for"


async def test_a_rate_limit_that_keeps_coming_back_is_reported_after_three_waits() -> None:
    limited = RawResponse(429, {"retry-after": "2"}, b"", False)
    poster = FakePoster(limited)
    sleeps: list[float] = []
    with pytest.raises(RateLimited):
        await build(poster, sleeps=sleeps).complete(request())
    assert len(poster.calls) == 4 and sleeps == [2.0, 2.0, 2.0]


@pytest.mark.parametrize("status", [400, 401, 403, 404, 422])
async def test_provider_client_errors_are_a_generic_upstream_error_and_never_leak_details(
    status: int,
) -> None:
    detail = f"invalid api key {KEY}".encode()
    poster = FakePoster(reply(status=status, raw=detail))
    with pytest.raises(UpstreamError) as caught:
        await build(poster).complete(request())
    assert KEY not in str(caught.value) and KEY not in json.dumps(caught.value.details)
    assert len(poster.calls) == 1  # not retried


@pytest.mark.parametrize(
    "raw",
    [
        b"not json", b"[]", b"{}", b'{"choices": []}', b'{"choices": [{}]}',
        b'{"choices": [{"message": {}}]}', b'{"choices": [{"message": {"content": 5}}]}',
        b'{"choices": [{"message": {"content": null}}]}',
    ],
)  # fmt: skip
async def test_malformed_provider_replies_are_an_upstream_error(raw: bytes) -> None:
    with pytest.raises(UpstreamError):
        await build(FakePoster(reply(raw=raw))).complete(request())


async def test_an_empty_completion_is_returned_as_empty_text_not_an_error() -> None:
    out = await build(FakePoster(reply(""))).complete(request())
    assert out.content == ""


# ---- network safety
async def test_a_provider_name_resolving_to_a_private_address_is_blocked() -> None:
    poster = FakePoster(reply())
    with pytest.raises(Forbidden):
        await build(poster, resolver=Resolver("10.0.0.5")).complete(request())
    assert poster.calls == []


# ---- secrets never appear anywhere they should not
async def test_the_key_and_the_prompt_are_never_logged(capsys: pytest.CaptureFixture[str]) -> None:
    from common.logging import configure_logging

    configure_logging("tools", "DEBUG")
    secret_prompt = "my private business plan"
    await build(FakePoster(reply())).complete(
        request(messages=[{"role": "user", "content": secret_prompt}])
    )
    with pytest.raises(UpstreamError):
        await build(FakePoster(reply(status=401, raw=KEY.encode()))).complete(request())
    out = capsys.readouterr().out
    assert KEY not in out
    assert secret_prompt not in out


# ---- round 2: a conservative pre-flight and a real trace record
async def test_the_preflight_assumes_the_worst_tokenisation_of_the_input() -> None:
    # 40,000 CJK characters: "chars / 4" says 10k tokens ($0.005); a tokeniser can need one token
    # per byte (3 per character), i.e. 120k tokens = $0.06, which does not fit a $0.05 cap
    poster = FakePoster(reply())
    service = build(poster, budget=LlmBudget(max_tokens=10_000_000, max_cost_usd=Decimal("0.05")))
    cjk = request(messages=[{"role": "user", "content": "\u6f22" * 40_000}], max_tokens=1)
    with pytest.raises(BudgetExceeded):
        await service.complete(cjk)
    assert poster.calls == []


async def test_an_ordinary_english_prompt_still_fits_a_small_budget() -> None:
    poster = FakePoster(reply(usage={"prompt_tokens": 2000, "completion_tokens": 100}))
    service = build(poster, budget=LlmBudget(max_tokens=60_000, max_cost_usd=Decimal("0.05")))
    long_prompt = request(messages=[{"role": "user", "content": "word " * 1600}], max_tokens=800)
    assert (await service.complete(long_prompt)).tokens_in == 2000


async def test_every_call_writes_an_llm_call_trace_record_without_the_prompt() -> None:
    sink: list[TraceRecord] = []
    poster = FakePoster(reply('{"score": 4}', usage={"prompt_tokens": 30, "completion_tokens": 7}))
    service = build(poster, tracer=Tracer("tools", sink.append))
    secret_prompt = "PRIVATE-STUDENT-IDEA-TEXT"
    await service.complete(request(messages=[{"role": "user", "content": secret_prompt}]))
    (record,) = sink
    assert record.kind == "llm_call" and record.run_id == "run_1" and record.agent == "scorer"
    assert (record.tokens_in, record.tokens_out) == (30, 7)
    assert record.cost_usd == pytest.approx(30 * 0.5e-6 + 7 * 1.5e-6)
    assert record.model == "llama-3.3-70b" and record.error is None
    dumped = record.model_dump_json()
    assert secret_prompt not in dumped and '{"score": 4}' not in dumped


async def test_a_refused_or_failed_call_is_traced_with_its_error() -> None:
    sink: list[TraceRecord] = []
    poster = FakePoster(reply())
    service = build(
        poster,
        budget=LlmBudget(max_tokens=100_000, max_cost_usd=Decimal("0.0000001")),
        tracer=Tracer("tools", sink.append),
    )
    with pytest.raises(BudgetExceeded):
        await service.complete(request(max_tokens=4096))
    assert sink[0].kind == "llm_call" and sink[0].error is not None


async def test_the_spend_of_a_run_is_what_its_calls_were_charged() -> None:
    svc = build(FakePoster(reply(usage={"prompt_tokens": 1000, "completion_tokens": 500})))
    assert svc.spend("run_1") == (0, Decimal(0))
    await svc.complete(request())
    tokens, cost = svc.spend("run_1")
    assert tokens == 1500 and cost == Decimal("0.00125")
    assert svc.spend("run_other") == (0, Decimal(0))


async def test_a_provider_error_code_is_reported_but_never_its_message() -> None:
    """Without the code, three live 400s (json mode needing the word JSON, a failed JSON generation)
    all read 'the model provider rejected the request'. The short code is an enum, the message is not."""
    body = json.dumps(
        {"error": {"code": "json_validate_failed", "message": f"bad key {KEY} in prompt"}}
    ).encode()
    poster = FakePoster(reply(status=400, raw=body))
    with pytest.raises(UpstreamError) as caught:
        await build(poster).complete(request())
    assert caught.value.details == {"status": 400, "provider_code": "json_validate_failed"}
    assert "json_validate_failed" in str(caught.value) and KEY not in str(caught.value)
    assert KEY not in json.dumps(caught.value.details)
    odd = json.dumps({"error": {"code": "has spaces and " + KEY}}).encode()
    with pytest.raises(UpstreamError) as caught2:
        await build(FakePoster(reply(status=400, raw=odd))).complete(request())
    assert caught2.value.details == {"status": 400}  # anything that is not a short enum is dropped


async def test_a_request_per_minute_cap_makes_the_third_call_wait_instead_of_meeting_a_429() -> (
    None
):
    """Gemini's free tier allows a few requests a minute: six scorers firing at once met 429 and every
    dimension abstained. With the cap set, the calls queue in M5."""
    config = parse_llm_config(
        {
            "aliases": {
                "hosted-default": {
                    "provider": "groq",
                    "base_url": "https://api.groq.com/openai/v1",
                    "model": "m",
                    "api_key_env": "GROQ_API_KEY",
                    "price_in_per_mtok": 0.5,
                    "price_out_per_mtok": 1.5,
                    "requests_per_minute": 2,
                }
            }
        },
        ALLOW,
    )
    now = [100.0]
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    service = LlmService(
        config=config,
        policy=UrlPolicy(ALLOW, Resolver()),
        poster=FakePoster(reply(), reply(), reply()),
        keys={"GROQ_API_KEY": KEY},
        budget=LlmBudget(max_tokens=60_000, max_cost_usd=Decimal("0.25")),
        sleep=sleep,
        clock=lambda: now[0],
    )
    for _ in range(3):
        await service.complete(request())
    assert len(slept) >= 1 and sum(slept) >= 59  # the third call waited for the minute window


async def test_a_daily_cap_429_is_not_waited_out_or_retried() -> None:
    body = b'{"error":{"details":[{"quotaId":"GenerateRequestsPerDayPerProjectPerModel"}]}}'
    poster = FakePoster(RawResponse(429, {}, body, False), RawResponse(429, {}, body, False))
    sleeps: list[float] = []
    with pytest.raises(RateLimited) as caught:
        await build(poster, sleeps=sleeps).complete(request())
    assert caught.value.details["daily_cap"] is True
    assert len(poster.calls) == 1 and sleeps == []


# ---- the fallback chain (issue #285) ---------------------------------------------------------
def chain_config(**second: Any) -> LlmConfig:
    return parse_llm_config(
        {
            "aliases": {
                "hosted-default": {
                    "provider": "groq",
                    "base_url": "https://api.groq.com/openai/v1",
                    "model": "primary",
                    "api_key_env": "GROQ_API_KEY",
                    "price_in_per_mtok": 0.5,
                    "price_out_per_mtok": 1.5,
                    "fallback": ["hosted-cheap"],
                },
                "hosted-cheap": {
                    "provider": "openai",
                    "base_url": "https://api.openai.com/v1",
                    "model": "second",
                    "api_key_env": "OPENAI_API_KEY",
                    "price_in_per_mtok": 0.1,
                    "price_out_per_mtok": 0.4,
                    **second,
                },
            }
        },
        ALLOW,
    )


def limited(after: str = "3", body: bytes = b"") -> RawResponse:
    return RawResponse(429, {"retry-after": after}, body, False)


async def test_a_rate_limited_primary_is_answered_by_its_fallback_and_says_so() -> None:
    poster = FakePoster(limited("90"), reply('{"score": 2}'))
    out = await build(poster, config=chain_config(), clock=[100.0]).complete(request())
    assert out.content == '{"score": 2}'
    assert (out.model, out.fallback_from) == ("second", "hosted-default")
    assert len(poster.calls) == 2  # one attempt on each entry, never more


async def test_a_cooling_primary_is_skipped_by_the_next_call_not_tried_again() -> None:
    poster = FakePoster(limited("90"), reply(), reply())
    service = build(poster, config=chain_config(), clock=[100.0])
    await service.complete(request())
    await service.complete(request())
    assert len(poster.calls) == 3  # call 1: primary then second; call 2: second only


async def test_a_daily_cap_keeps_the_primary_out_for_a_day() -> None:
    capped = limited("1", b'{"error":{"details":[{"quotaId":"GenerateRequestsPerDayPerProject"}]}}')
    poster = FakePoster(capped, reply(), reply())
    now = [100.0]
    service = build(poster, config=chain_config(), clock=now)
    await service.complete(request())
    now[0] = 100.0 + 3600  # an hour later it is still out
    await service.complete(request())
    assert len(poster.calls) == 3


async def test_a_refusal_caused_by_our_own_request_does_not_walk_the_chain() -> None:
    poster = FakePoster(reply(status=400, raw=b'{"error":{"message":"bad request"}}'), reply())
    with pytest.raises(UpstreamError):
        await build(poster, config=chain_config(), clock=[100.0]).complete(request())
    assert len(poster.calls) == 1  # a 400 is raised as UpstreamError by the poster: no second try


async def test_when_every_entry_fails_the_last_error_is_raised() -> None:
    poster = FakePoster(limited("90"), limited("40"))
    with pytest.raises(RateLimited) as caught:
        await build(poster, config=chain_config(), clock=[100.0]).complete(request())
    assert caught.value.details["retry_after"] == 40
    assert len(poster.calls) == 2


async def test_an_entry_without_a_key_is_skipped_to_the_next_one() -> None:
    poster = FakePoster(reply('{"score": 4}'))
    out = await build(
        poster, keys={"OPENAI_API_KEY": "sk-other"}, config=chain_config(), clock=[100.0]
    ).complete(request())
    assert out.fallback_from == "hosted-default" and len(poster.calls) == 1


def three_chain() -> LlmConfig:
    base = {"provider": "p", "price_in_per_mtok": 0, "price_out_per_mtok": 0}
    aliases: dict[str, Any] = {
        name: {**base, "base_url": f"https://{h}/v1", "model": f"model-{name}", "api_key_env": k}
        for name, (h, k) in {
            "a": ("api.groq.com", "GROQ_API_KEY"), "b": ("api.openai.com", "OPENAI_API_KEY"),
            "c": ("api.groq.com", "GROQ_API_KEY"),
        }.items()
    }  # fmt: skip
    aliases["a"]["fallback"] = ["b", "c"]
    aliases["b"]["fallback"] = ["c"]  # an entry may have a chain of its own
    return parse_llm_config({"aliases": aliases}, ALLOW)


async def test_a_missing_key_skips_that_provider_and_the_next_one_answers() -> None:
    poster = FakePoster(reply('{"score": 1}'))
    out = await build(
        poster, keys={"GROQ_API_KEY": KEY}, config=three_chain(), clock=[100.0]
    ).complete(request(model="a"))
    assert (out.alias, out.model, out.fallback_from) == ("a", "model-a", None)
    out = await build(
        poster, keys={"OPENAI_API_KEY": "sk"}, config=three_chain(), clock=[100.0]
    ).complete(request(model="a"))
    assert (out.alias, out.model, out.fallback_from) == ("b", "model-b", "a")
    assert len(poster.calls) == 2  # the keyless entry cost no call


async def test_a_429_on_the_first_provider_names_the_model_that_really_answered() -> None:
    poster = FakePoster(limited("90"), reply('{"score": 2}'))
    out = await build(poster, config=three_chain(), clock=[100.0]).complete(request(model="a"))
    assert (out.alias, out.model, out.fallback_from) == ("b", "model-b", "a")
    assert poster.calls[1]["body"]["model"] == "model-b"


async def test_cooling_aliases_before_an_unkeyed_tail_are_not_reported_as_not_configured() -> None:
    # live on 2026-12-06: only GROQ_API_KEY was set, the keyed aliases were cooling, the chain ended in
    # providers without a key, and every call was answered "model alias is not configured" without a try
    config = three_chain()
    config.aliases["a"].fallback[:] = ["c", "b"]  # b (OPENAI, no key) is the tail
    limited = RawResponse(status=429, headers={"retry-after": "300"}, body=b"{}", truncated=False)
    poster = FakePoster(limited, limited, reply('{"score": 2}'))
    service = build(poster, keys={"GROQ_API_KEY": KEY}, config=config, clock=[100.0])
    with pytest.raises(RateLimited):
        await service.complete(request(model="a"))
    out = await service.complete(request(model="a"))  # a and c are cooling now
    assert (out.alias, out.fallback_from) == ("c", "a") and len(poster.calls) == 3


async def test_availability_ignores_aliases_without_a_key() -> None:
    # an alias with no key is never called, so it never cools: counted, it would always say "available"
    config = three_chain()
    config.aliases["a"].fallback[:] = ["c", "b"]
    limited = RawResponse(status=429, headers={"retry-after": "300"}, body=b"{}", truncated=False)
    service = build(FakePoster(limited), keys={"GROQ_API_KEY": KEY}, config=config, clock=[100.0])
    assert service.availability() == 0
    with pytest.raises(RateLimited):
        await service.complete(request(model="a"))
    assert service.availability() > 0


async def test_a_full_token_window_hands_the_call_to_the_fallback_instead_of_queueing() -> None:
    # live on 2026-12-06: scorer calls queued behind Groq's tokens-per-minute cap until the chain budget
    # ran out (Discover: 720 s, nothing scored) while a later provider had room
    config = chain_config()
    primary = config.aliases["hosted-default"]
    config.aliases["hosted-default"] = primary.model_copy(update={"tokens_per_minute": 1})
    sleeps: list[float] = []
    poster = FakePoster(reply('{"score": 1}'))
    service = build(poster, config=config, sleeps=sleeps, clock=[100.0])
    first = await service.complete(request())
    second = await service.complete(request())
    assert (first.alias, second.alias) == ("hosted-default", "hosted-cheap")
    assert sleeps == [], "it did not wait for the primary's window"


async def test_a_pinned_call_still_queues_for_its_own_token_window() -> None:
    config = chain_config()
    primary = config.aliases["hosted-default"]
    config.aliases["hosted-default"] = primary.model_copy(update={"tokens_per_minute": 1})
    sleeps: list[float] = []
    service = build(FakePoster(reply()), config=config, sleeps=sleeps, clock=[100.0])
    pinned = request(allow_fallback=False)
    await service.complete(pinned)
    with pytest.raises(RateLimited, match="token budget"):
        await service.complete(pinned)  # the fake clock never moves: it waits, then gives up
    assert sleeps, "a pinned run waits for its model"


async def test_when_no_key_of_the_chain_is_set_the_error_says_not_configured() -> None:
    with pytest.raises(UpstreamError, match="not configured"):
        await build(FakePoster(reply()), keys={}, config=three_chain()).complete(request(model="a"))


def test_a_fallback_must_exist_and_may_not_repeat() -> None:
    base = {
        "provider": "groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "m",
        "api_key_env": "GROQ_API_KEY",
        "price_in_per_mtok": 0,
        "price_out_per_mtok": 0,
    }
    for bad, text in (
        ({"a": {**base, "fallback": ["zzz"]}}, "not an alias"),
        ({"a": {**base, "fallback": ["a"]}}, "repeats"),
    ):
        with pytest.raises(ValueError, match=text):
            parse_llm_config({"aliases": bad}, ALLOW)


async def test_pinning_a_call_with_allow_fallback_false_never_uses_the_fallback() -> None:
    poster = FakePoster(limited("90"), reply())
    with pytest.raises(RateLimited):
        await build(poster, config=chain_config(), clock=[100.0]).complete(
            request(allow_fallback=False)
        )
    assert len(poster.calls) == 1


async def test_the_answer_names_the_alias_that_gave_it() -> None:
    plain = await build(FakePoster(reply()), config=chain_config()).complete(request())
    assert (plain.alias, plain.fallback_from) == ("hosted-default", None)
    fell = await build(
        FakePoster(limited("90"), reply()), config=chain_config(), clock=[100.0]
    ).complete(request())
    assert (fell.alias, fell.fallback_from) == ("hosted-cheap", "hosted-default")


async def test_the_whole_chain_ends_inside_the_budget_the_caller_waits_for() -> None:
    """Primary times out on every attempt; the fallback must still get a call that fits."""
    from svc_tools.services.llm import CHAIN_BUDGET_S

    now = [0.0]
    used: list[float] = []

    class SlowPoster:
        def __init__(self) -> None:
            self.calls: list[float] = []

        async def post(self, checked, headers, body, timeout_s, max_bytes):  # type: ignore[no-untyped-def]
            self.calls.append(timeout_s)
            if "api.groq.com" in str(checked):
                now[0] += timeout_s  # the primary hangs until its timeout
                raise UpstreamTimeout("slow")
            used.append(timeout_s)
            return reply()

    async def sleep(seconds: float) -> None:
        now[0] += seconds

    service = LlmService(
        config=chain_config(timeout_s=90),
        policy=UrlPolicy(ALLOW, Resolver()),
        poster=SlowPoster(),
        keys={"GROQ_API_KEY": KEY, "OPENAI_API_KEY": "sk-other"},
        budget=LlmBudget(max_tokens=60_000, max_cost_usd=Decimal("0.25")),
        sleep=sleep,
        clock=lambda: now[0],
    )
    out = await service.complete(request())
    assert out.alias == "hosted-cheap"
    assert now[0] <= CHAIN_BUDGET_S  # nothing ran past the budget
    assert all(t <= CHAIN_BUDGET_S for t in used)


async def test_a_reasoning_alias_gets_room_to_think_before_it_answers() -> None:
    """glm-4.5-flash used 799 of 800 tokens thinking and answered nothing (2026-12-03 probe)."""
    sent: list[dict[str, Any]] = []

    class Capture(FakePoster):
        async def post(self, checked, headers, body, timeout_s, max_bytes):  # type: ignore[no-untyped-def]
            sent.append(json.loads(body))
            return await super().post(checked, headers, body, timeout_s, max_bytes)

    config = chain_config(min_completion_tokens=4096)
    await build(Capture(limited("90"), reply()), config=config, clock=[100.0]).complete(
        request(max_tokens=800)
    )
    assert [b["max_tokens"] for b in sent] == [
        800,
        4096,
    ]  # the primary keeps 800, the fallback 4096


async def test_an_alias_with_a_concurrency_limit_serves_one_call_at_a_time() -> None:
    import asyncio as aio

    running = 0
    peak = 0

    class Gate(FakePoster):
        async def post(self, checked, headers, body, timeout_s, max_bytes):  # type: ignore[no-untyped-def]
            nonlocal running, peak
            running += 1
            peak = max(peak, running)
            await aio.sleep(0.01)
            running -= 1
            return reply()

    config = chain_config()  # hosted-cheap is second; limit the primary instead
    limited_config = parse_llm_config(
        {
            "aliases": {
                "hosted-default": {
                    **config.aliases["hosted-default"].model_dump(),
                    "fallback": [],
                    "max_concurrency": 1,
                }
            }
        },
        ALLOW,
    )
    service = build(Gate(), config=limited_config, clock=[100.0])
    await aio.gather(*(service.complete(request()) for _ in range(4)))
    assert peak == 1


async def test_the_preflight_prices_the_completion_cap_that_is_really_sent() -> None:
    """A reasoning alias sends 4096 even when the caller asked for 800 (#298 review)."""
    cfg = chain_config(min_completion_tokens=4096, price_out_per_mtok=1000.0)
    tight = LlmBudget(max_tokens=60_000, max_cost_usd=Decimal("0.003"))
    # 800 tokens at 1000 USD per million = 0.0008 would pass; 4096 = 0.0041 must be refused
    service = build(FakePoster(reply()), config=cfg, budget=tight, clock=[100.0])
    with pytest.raises(BudgetExceeded):
        await service.complete(request(model="hosted-cheap", max_tokens=800))


def test_six_dimensions_answered_by_the_fallback_stay_inside_the_validate_budget() -> None:
    """Arithmetic behind the 60k validate budget (config/budgets.yaml), measured sizes 2026-12-03:
    prompt about 2,000 tokens, Z.ai reply 1.2k to 2.7k (cap 4,096). Six dimensions, one attempt
    each, at the cap: 6 x (2,000 + 4,096) = 36.6k. With M10's one retry on every dimension and the
    cap hit each time it is 73k: over the budget, so that worst case is a refused call, not a
    silent overspend."""
    prompt, cap, dims, budget = 2000, 4096, 6, 60_000
    assert dims * (prompt + cap) <= budget  # one attempt each at the cap
    assert dims * (prompt + 2700) <= budget / 2  # typical replies, even with every retry
    assert 2 * dims * (prompt + cap) > budget  # the documented worst case


async def test_availability_is_zero_until_a_daily_cap_is_seen_then_a_day() -> None:
    capped = limited("1", b'{"error":{"details":[{"quotaId":"GenerateRequestsPerDayPerProject"}]}}')
    service = build(FakePoster(capped, capped), config=chain_config(), clock=[100.0])
    assert service.availability() == 0
    with pytest.raises(RateLimited):
        await service.complete(request())  # both aliases of the chain are capped
    assert service.availability() >= 86000

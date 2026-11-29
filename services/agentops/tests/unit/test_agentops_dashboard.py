"""The M13 dashboard numbers: cost per verdict, latency per agent, cache hits, fallbacks, errors."""

from typing import Any

from agentops.dashboard import render, summarise


def rec(agent: str, kind: str = "llm_call", **kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "agent": agent,
        "kind": kind,
        "latency_ms": 100,
        "cost_usd": 0.0,
        "cache_hit": False,
        "fallback": None,
        "error": None,
        "ts": "2026-11-29T10:00:00Z",
    }
    return {**base, **kw}


def verdict(label: str, ts: str = "2026-11-29T10:00:05Z") -> dict[str, Any]:
    return rec(
        "orchestrator", "decision", output={"decision": "m11_verdict", "verdict": label}, ts=ts
    )


RUNS = [
    [
        rec("scorer", latency_ms=1000, cost_usd=0.002),
        rec("scorer", latency_ms=3000, cost_usd=0.002, fallback="hosted-default"),
        rec("critic", latency_ms=200, cache_hit=True),
        verdict("PIVOT"),
    ],
    [rec("scorer", latency_ms=2000, cost_usd=0.004, error="UpstreamError: x"), verdict("NO-GO")],
    [rec("scorer", latency_ms=500, cost_usd=0.001)],  # a run that never reached a verdict
]


def test_summary_counts_runs_verdicts_and_cost_per_verdict() -> None:
    s = summarise(RUNS)
    assert s["runs"] == 3 and s["verdicts"] == {"PIVOT": 1, "NO-GO": 1}
    assert s["cost_usd_total"] == 0.009
    assert s["cost_per_verdict_usd"] == 0.0045  # 0.009 spent, 2 verdicts reached
    assert s["cost_per_run_usd"] == 0.003


def test_summary_has_latency_percentiles_per_agent() -> None:
    scorer = summarise(RUNS)["agents"]["scorer"]
    assert scorer["calls"] == 4 and scorer["p50_ms"] == 1500.0 and scorer["max_ms"] == 3000
    assert summarise(RUNS)["agents"]["critic"]["calls"] == 1


def test_summary_has_cache_fallback_and_error_rates() -> None:
    s = summarise(RUNS)
    assert s["cache_hit_rate"] == round(1 / 5, 4)  # 5 llm calls, one cache hit
    assert s["fallbacks"] == 1 and s["errors"] == 1


def test_an_empty_input_gives_zeros_not_a_crash_and_a_readable_table() -> None:
    s = summarise([])
    assert s["runs"] == 0 and s["cost_per_verdict_usd"] is None
    assert "runs: 0" in render(s)
    assert "cost per verdict" in render(summarise(RUNS))

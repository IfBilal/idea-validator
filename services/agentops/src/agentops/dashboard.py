"""M13 dashboard: what a run costs and how the agents behave, from the trace records.

``python -m agentops.dashboard --url http://agentops:8000`` scans the newest runs and prints
cost per verdict and per run, latency percentiles per agent, the cache hit rate of model calls,
fallbacks and errors. It reads the same traces as the drift report (``agentops.drift``), with
the same credentials. Rejected inputs are counted by the gateway rail, which writes no trace
records, so they are not shown here.
"""

import argparse
import json
import os
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from typing import Any

from .drift import MAX_RUNS_SCANNED, extract_verdicts, runs_from_url

MODEL_CALL = "llm_call"


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct
    low = int(rank)
    return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (rank - low)


def summarise(runs: Iterable[list[dict[str, Any]]]) -> dict[str, Any]:
    run_list = [list(r) for r in runs]
    verdicts = Counter(extract_verdicts(run_list))
    reached = sum(verdicts.values())
    cost = 0.0
    latencies: dict[str, list[float]] = defaultdict(list)
    model_calls = cache_hits = fallbacks = errors = 0
    for records in run_list:
        for rec in records:
            cost += float(rec.get("cost_usd") or 0.0)
            if rec.get("error"):
                errors += 1
            if rec.get("fallback"):
                fallbacks += 1
            if rec.get("kind") == MODEL_CALL:
                model_calls += 1
                cache_hits += 1 if rec.get("cache_hit") else 0
                agent = str(rec.get("agent") or "unknown")
                latencies[agent].append(float(rec.get("latency_ms") or 0.0))
    agents = {
        agent: {
            "calls": len(values),
            "p50_ms": round(statistics.median(values), 1),
            "p95_ms": round(_percentile(values, 0.95), 1),
            "max_ms": max(values),
        }
        for agent, values in sorted(latencies.items())
    }
    return {
        "runs": len(run_list),
        "verdicts": dict(verdicts),
        "cost_usd_total": round(cost, 6),
        "cost_per_run_usd": round(cost / len(run_list), 6) if run_list else None,
        "cost_per_verdict_usd": round(cost / reached, 6) if reached else None,
        "agents": agents,
        "cache_hit_rate": round(cache_hits / model_calls, 4) if model_calls else None,
        "fallbacks": fallbacks,
        "errors": errors,
    }


def render(summary: dict[str, Any]) -> str:
    def usd(value: float | None) -> str:
        return "n/a" if value is None else f"${value:.4f}"

    lines = [
        f"runs: {summary['runs']}   verdicts: {summary['verdicts']}",
        f"cost per verdict: {usd(summary['cost_per_verdict_usd'])}   "
        f"per run: {usd(summary['cost_per_run_usd'])}   total: {usd(summary['cost_usd_total'])}",
        f"cache hit rate (model calls): {summary['cache_hit_rate']}   "
        f"fallbacks: {summary['fallbacks']}   errors: {summary['errors']}",
        "",
        f"{'agent':20}{'calls':>7}{'p50 ms':>10}{'p95 ms':>10}{'max ms':>10}",
    ]
    for agent, a in summary["agents"].items():
        lines.append(
            f"{agent:20}{a['calls']:>7}{a['p50_ms']:>10.0f}{a['p95_ms']:>10.0f}{a['max_ms']:>10.0f}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agentops.dashboard", description=__doc__)
    parser.add_argument("--url", default=os.environ.get("AGENTOPS_URL"), help="M13 base URL")
    parser.add_argument("--limit", type=int, default=MAX_RUNS_SCANNED)
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    if not args.url:
        print("--url (or AGENTOPS_URL) is required", file=sys.stderr)
        return 2
    runs = runs_from_url(
        args.url, os.environ.get("INTERNAL_TOKEN"), args.limit, os.environ.get("ADMIN_TOKEN")
    )
    summary = summarise(runs)
    print(json.dumps(summary, indent=2) if args.json else render(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())

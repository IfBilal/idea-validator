"""M5 counts what a run's model calls cost; the step runner copies it into the ledger (the budget meter)."""

from typing import Any

from common.budget import BudgetLedger, BudgetLimits, Spend
from common.tracing import Tracer
from svc_orchestrator.repositories.events import InMemoryPublisher, RunEmitter
from svc_orchestrator.services.run_config import run_config_from
from svc_orchestrator.services.steps import StepRunner
from svc_orchestrator.testing import FakeRedis

CONFIG = run_config_from(
    {
        "validate": {
            "max_retries": 0,
            "max_tokens": 100000,
            "max_pages": 10,
            "max_steps": 50,
            "max_cost_usd": 1.0,
        }
    },
    "validate",
)


def make(llm_spend: Any, redis: FakeRedis | None = None) -> tuple[StepRunner, BudgetLedger]:
    redis = redis or FakeRedis()
    ledger = BudgetLedger(
        redis,
        "run_1",
        BudgetLimits(max_tokens=100000, max_pages=10, max_steps=50, max_cost_usd=1.0),
    )
    runner = StepRunner(
        run_id="run_1",
        config=CONFIG,
        ledger=ledger,
        tracer=Tracer("orchestrator", sink=lambda r: None),
        emitter=RunEmitter("run_1", InMemoryPublisher()),
        llm_spend=llm_spend,
    )
    return runner, ledger


async def step(runner: StepRunner, name: str) -> None:
    async def call() -> dict[str, bool]:
        return {"ok": True}

    await runner.run(
        {}, name, agent="orchestrator", tool=f"t.{name}", inputs={"n": name}, call=call, timeout_s=1
    )


async def test_model_spend_reaches_the_ledger_once_not_twice() -> None:
    totals = [
        Spend(tokens=1200, cost_usd=0.004),
        Spend(tokens=1200, cost_usd=0.004),
        Spend(tokens=3000, cost_usd=0.01),
    ]

    async def source() -> Spend:
        return totals.pop(0)

    runner, ledger = make(source)
    await step(runner, "a")
    assert (await ledger.spent()).tokens == 1200
    await step(runner, "b")  # M5's total did not change: nothing is added again
    assert (await ledger.spent()).tokens == 1200
    await step(runner, "c")
    spent = await ledger.spent()
    assert spent.tokens == 3000 and spent.cost_usd == 0.01 and spent.steps == 3


async def test_a_failing_meter_never_fails_the_step() -> None:
    async def broken() -> Spend:
        raise RuntimeError("M5 is down")

    runner, ledger = make(broken)
    await step(runner, "a")
    assert (await ledger.spent()).steps == 1


async def test_a_restarted_process_does_not_double_count() -> None:
    redis = FakeRedis()

    async def source() -> Spend:
        return Spend(tokens=500, cost_usd=0.002)

    first, ledger = make(source, redis)
    await step(first, "a")
    second, _ = make(source, redis)  # a new runner after a restart: M5 still reports the same total
    await step(second, "b")
    assert (await ledger.spent()).tokens == 500


async def test_without_a_meter_the_ledger_is_unchanged() -> None:
    runner, ledger = make(None)
    await step(runner, "a")
    assert (await ledger.spent()).tokens == 0

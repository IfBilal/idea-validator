"""Admission (issue #275): a busy answer at once, a per-user limit, a fail-fast quota check."""

import dataclasses
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver

from common.errors import RateLimited, Unavailable
from svc_orchestrator.models.api import StartRun
from svc_orchestrator.services.runs import RunService
from svc_orchestrator.testing import Rig


def body(user: str = "u1", n: int = 1) -> StartRun:
    return StartRun.model_validate(
        {
            "kind": "validate",
            "user_id": user,
            "input": {"idea_text": f"idea number {n}", "idea_id": f"i{n}", "version": 1},
        }
    )


def make(concurrent: int, per_user: int, spend: Any = None) -> tuple[RunService, Rig]:
    rig = Rig()
    rig.clients = dataclasses.replace(rig.clients, spend=spend)
    config = rig.config.model_copy(
        update={"max_concurrent_runs": concurrent, "max_runs_per_user": per_user}
    )
    return RunService(context_factory=rig.context, checkpointer=MemorySaver(), config=config), rig


class Meter:
    def __init__(self, wait: int | Exception) -> None:
        self.wait, self.calls = wait, 0

    async def retry_after(self) -> int:
        self.calls += 1
        if isinstance(self.wait, Exception):
            raise self.wait
        return self.wait


async def test_a_run_over_the_global_cap_is_refused_at_once_with_a_plain_message() -> None:
    service, _ = make(2, 2)
    ids = [await service.start(body(f"u{i}", i)) for i in range(2)]  # both still running
    with pytest.raises(RateLimited) as busy:
        await service.start(body("u9", 9))
    assert busy.value.details == {"busy": True, "retry_after": 30}
    assert "busy" in busy.value.message
    for run_id in ids:
        await service.wait(run_id)
    assert await service.start(body("u9", 9))  # a slot is free again


async def test_one_user_cannot_hold_more_than_their_share() -> None:
    service, _ = make(5, 1)
    first = await service.start(body("u1", 1))
    with pytest.raises(RateLimited) as busy:
        await service.start(body("u1", 2))
    assert "You already have 1 validations running" in busy.value.message
    await service.start(body("u2", 3))  # another user is not affected
    await service.wait(first)


async def test_no_quota_fails_fast_before_any_run_exists() -> None:
    meter = Meter(86400)
    service, _ = make(3, 3, meter)
    with pytest.raises(RateLimited) as out:
        await service.start(body())
    assert out.value.details == {"quota": True, "retry_after": 86400}
    assert "tomorrow" in out.value.message
    assert service._runs == {}  # nothing was started or stored


async def test_a_short_wait_names_minutes() -> None:
    service, _ = make(3, 3, Meter(90))
    with pytest.raises(RateLimited) as out:
        await service.start(body())
    assert "2 minute" in out.value.message


@pytest.mark.parametrize("meter", [None, Meter(0), Meter(Unavailable("M5 down"))])
async def test_unknown_or_fine_quota_lets_the_run_start(meter: Any) -> None:
    service, _ = make(3, 3, meter)
    run_id = await service.start(body())
    await service.wait(run_id)


class SlowMeter:
    """A quota check that yields to the event loop, like the real HTTP call to M5."""

    async def retry_after(self) -> int:
        import asyncio

        await asyncio.sleep(0.05)
        return 0


async def test_two_simultaneous_starts_cannot_both_pass_a_cap_of_one() -> None:
    # review finding (TOCTOU): the check and the insert used to be separated by an await
    import asyncio

    service, _ = make(1, 5, SlowMeter())
    results = await asyncio.gather(
        service.start(body("u1", 1)), service.start(body("u2", 2)), return_exceptions=True
    )
    started = [r for r in results if isinstance(r, str)]
    refused = [r for r in results if isinstance(r, RateLimited)]
    assert len(started) == 1 and len(refused) == 1
    assert len(service._runs) == 1 and service._pending == {}
    await service.wait(started[0])


async def test_a_run_that_waits_for_a_person_still_counts_for_that_user() -> None:
    # review finding: parked runs resumed later must not run past the per-user cap
    from svc_orchestrator.models.state import RunStatus

    service, _ = make(5, 1)
    first = await service.start(body("u1", 1))
    await service.wait(first)
    service._runs[first].status = RunStatus.AWAITING_INPUT  # parked, not executing
    with pytest.raises(RateLimited):
        await service.start(body("u1", 2))
    await service.start(body("u2", 3))  # the global cap counts only executing runs

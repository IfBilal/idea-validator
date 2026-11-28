import pytest

from common.errors import RateLimited
from svc_tools.services.llm import TokenPacer


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


async def test_calls_that_fit_the_minute_do_not_wait() -> None:
    clock = Clock()
    pacer = TokenPacer(8000, clock.sleep, clock)
    await pacer.acquire(3000)
    await pacer.acquire(3000)
    assert clock.sleeps == []


async def test_a_call_that_would_exceed_the_cap_waits_for_the_window_to_move() -> None:
    clock = Clock()
    pacer = TokenPacer(8000, clock.sleep, clock)
    await pacer.acquire(5000)
    await pacer.acquire(5000)  # 10,000 in one minute: must wait for the first to age out
    assert sum(clock.sleeps) == pytest.approx(60.0)


async def test_one_call_bigger_than_the_cap_goes_through_alone() -> None:
    clock = Clock()
    await TokenPacer(8000, clock.sleep, clock).acquire(20000)
    assert clock.sleeps == []


async def test_a_wait_beyond_the_maximum_is_refused_as_rate_limited(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("svc_tools.services.llm.PACE_MAX_WAIT_S", 30.0)
    clock = Clock()
    pacer = TokenPacer(8000, clock.sleep, clock)
    await pacer.acquire(7900)
    with pytest.raises(RateLimited):
        await pacer.acquire(7900)


async def test_settling_a_reservation_frees_the_unused_tokens() -> None:
    clock = Clock()
    pacer = TokenPacer(8000, clock.sleep, clock)
    first = await pacer.acquire(6000)  # prompt estimate plus the output cap
    TokenPacer.settle(first, 2500)  # the provider reported far less
    await pacer.acquire(5000)  # 2,500 + 5,000 fits: no wait
    assert clock.sleeps == []

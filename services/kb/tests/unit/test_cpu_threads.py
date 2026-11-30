"""ONNX thread count follows the container's CPU quota, not the host's core count.

Found while measuring search latency: with the default (one thread per host core) a 4-CPU container
spent its quota in a burst and was then throttled, so the reranker took about 2.5x longer than with
threads equal to the quota (509 ms against 221 ms under a 4-CPU cgroup quota, same model, same scores).
"""

from pathlib import Path
from typing import Any, ClassVar

import pytest

from svc_kb.services import cpus as cpus_mod
from svc_kb.services import models as models_mod


def usable_cpus(**kwargs: Any) -> int:
    """The real function with host and affinity pinned to 16 unless a test says otherwise."""
    kwargs.setdefault("host", 16)
    kwargs.setdefault("affinity", 16)
    return cpus_mod.usable_cpus(**kwargs)


def cgroup2(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "cpu.max"
    path.write_text(text)
    return path


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("400000 100000\n", 4),  # exactly four CPUs
        (
            "250000 100000\n",
            3,
        ),  # two and a half rounds up: never fewer threads than the quota allows
        ("50000 100000\n", 1),  # half a CPU is still one thread
        ("max 100000\n", 16),  # no quota: the host cores (capped by affinity below)
        ("garbage\n", 16),  # unreadable: do not guess a small number
        ("", 16),
        ("0 100000\n", 16),  # a zero quota is not a limit
        ("400000 0\n", 16),  # a zero period cannot be divided by
    ],
)
def test_cgroup_v2_quota_sets_the_thread_count(tmp_path: Path, text: str, expected: int) -> None:
    got = usable_cpus(cpu_max=cgroup2(tmp_path, text), cfs_quota=None, cfs_period=None, host=16)
    assert got == expected


def test_cgroup_v1_quota_is_read_when_there_is_no_v2_file(tmp_path: Path) -> None:
    quota, period = tmp_path / "q", tmp_path / "p"
    quota.write_text("200000\n")
    period.write_text("100000\n")
    assert (
        usable_cpus(
            cpu_max=tmp_path / "missing", cfs_quota=quota, cfs_period=period, host=16, affinity=16
        )
        == 2
    )
    quota.write_text("-1\n")  # v1 spells "no limit" as -1
    assert (
        usable_cpus(
            cpu_max=tmp_path / "missing", cfs_quota=quota, cfs_period=period, host=16, affinity=16
        )
        == 16
    )


def test_cpu_affinity_caps_the_count_even_without_a_quota(tmp_path: Path) -> None:
    got = usable_cpus(
        cpu_max=cgroup2(tmp_path, "max 100000"),
        cfs_quota=None,
        cfs_period=None,
        host=16,
        affinity=6,
    )
    assert got == 6


def test_the_smaller_of_quota_and_affinity_wins(tmp_path: Path) -> None:
    path = cgroup2(tmp_path, "800000 100000")
    assert usable_cpus(cpu_max=path, cfs_quota=None, cfs_period=None, host=16, affinity=3) == 3
    assert usable_cpus(cpu_max=path, cfs_quota=None, cfs_period=None, host=16, affinity=12) == 8


def test_the_count_is_never_below_one(tmp_path: Path) -> None:
    assert (
        usable_cpus(
            cpu_max=cgroup2(tmp_path, "max 100000"),
            cfs_quota=None,
            cfs_period=None,
            host=0,
            affinity=0,
        )
        == 1
    )


class Spy:
    seen: ClassVar[list[dict[str, Any]]] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        Spy.seen.append(kwargs)


def test_all_three_models_get_the_thread_count(monkeypatch: pytest.MonkeyPatch) -> None:
    Spy.seen = []
    for name in ("TextEmbedding", "SparseTextEmbedding", "TextCrossEncoder"):
        monkeypatch.setattr(models_mod, name, Spy)
    m = models_mod.FastEmbedModels(threads=3)
    _ = (m._dense, m._sparse, m._rerank)
    assert [s["threads"] for s in Spy.seen] == [3, 3, 3]


def test_without_an_explicit_count_the_container_quota_is_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Spy.seen = []
    monkeypatch.setattr(models_mod, "TextCrossEncoder", Spy)
    monkeypatch.setattr(models_mod, "usable_cpus", lambda: 5)
    _ = models_mod.FastEmbedModels()._rerank
    assert Spy.seen[0]["threads"] == 5


def test_an_explicit_count_below_one_is_refused() -> None:
    with pytest.raises(ValueError, match="threads"):
        models_mod.FastEmbedModels(threads=0)

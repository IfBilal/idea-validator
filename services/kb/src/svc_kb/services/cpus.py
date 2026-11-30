"""How many CPUs this process may really use: the container quota and affinity, not the host.

ONNX Runtime starts one thread per core it sees. In a container limited to N CPUs on a bigger host,
that many threads spend the quota in a burst and are then throttled for the rest of the scheduling
period. That made the cross-encoder about 2.5x slower than with N threads (509 ms against 221 ms for
12 chunks under a 4-CPU cgroup quota). Reading the quota here keeps the thread count right without
any per-cluster setting.
"""

import math
import os
from pathlib import Path

CGROUP2_CPU_MAX = Path("/sys/fs/cgroup/cpu.max")  # "<quota> <period>" or "max <period>"
CGROUP1_QUOTA = Path("/sys/fs/cgroup/cpu/cpu.cfs_quota_us")  # -1 means no limit
CGROUP1_PERIOD = Path("/sys/fs/cgroup/cpu/cpu.cfs_period_us")


def _read(path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        return path.read_text().strip()
    except OSError:
        return None


def _ratio(quota: str | None, period: str | None) -> int | None:
    """Whole CPUs a quota allows (rounded up), or None when there is no usable limit."""
    try:
        q, p = float(quota or ""), float(period or "")
    except ValueError:
        return None
    if q <= 0 or p <= 0:
        return None
    return max(1, math.ceil(q / p))


def _quota_cpus(
    cpu_max: Path | None, cfs_quota: Path | None, cfs_period: Path | None
) -> int | None:
    v2 = _read(cpu_max)
    if v2:
        parts = v2.split()
        return _ratio(parts[0], parts[1]) if len(parts) == 2 else None
    return _ratio(_read(cfs_quota), _read(cfs_period))


def _affinity() -> int:
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def usable_cpus(
    *,
    cpu_max: Path | None = CGROUP2_CPU_MAX,
    cfs_quota: Path | None = CGROUP1_QUOTA,
    cfs_period: Path | None = CGROUP1_PERIOD,
    host: int | None = None,
    affinity: int | None = None,
) -> int:
    """The smaller of the container CPU quota, the CPU affinity and the host cores (at least 1)."""
    limit = host if host is not None else (os.cpu_count() or 1)
    pinned = affinity if affinity is not None else _affinity()
    quota = _quota_cpus(cpu_max, cfs_quota, cfs_period)
    candidates = [c for c in (limit, pinned, quota) if c is not None and c > 0]
    return max(1, min(candidates)) if candidates else 1

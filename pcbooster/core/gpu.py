"""Per-process GPU use from Windows performance counters (the same source Task Manager uses)."""
from __future__ import annotations

import re
from collections import defaultdict

try:
    import win32pdh
except ImportError:  # pragma: no cover
    win32pdh = None

_PID = re.compile(r"pid_(\d+)_")
_ENG = re.compile(r"engtype_(.+)$")


class GpuMonitor:
    """Call sample() every refresh. Utilization needs two samples, so the first returns zeros."""

    def __init__(self):
        self.available = False
        self._q = None
        try:
            self._q = win32pdh.OpenQuery()
            self._util = win32pdh.AddEnglishCounter(self._q, r"\GPU Engine(*)\Utilization Percentage")
            self._mem = win32pdh.AddEnglishCounter(self._q, r"\GPU Process Memory(*)\Dedicated Usage")
            win32pdh.CollectQueryData(self._q)
            self.available = True
        except Exception:
            self.available = False

    def sample(self) -> tuple[float, dict[int, float], dict[int, int]]:
        """Returns (total_gpu_percent, pid -> gpu %, pid -> dedicated GPU memory bytes)."""
        if not self.available:
            return 0.0, {}, {}
        try:
            win32pdh.CollectQueryData(self._q)
            util = win32pdh.GetFormattedCounterArray(self._util, win32pdh.PDH_FMT_DOUBLE)
        except Exception:
            util = {}
        try:
            mem = win32pdh.GetFormattedCounterArray(self._mem, win32pdh.PDH_FMT_LARGE)
        except Exception:
            mem = {}
        return aggregate(util, mem)


def aggregate(util: dict[str, float], mem: dict[str, int]):
    # Like Task Manager: a process's GPU % is its busiest engine type; total is the busiest engine type overall.
    per_pid_eng: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    total_eng: dict[str, float] = defaultdict(float)
    for inst, val in util.items():
        m, e = _PID.search(inst), _ENG.search(inst)
        if not m or not e or val <= 0:
            continue
        pid, eng = int(m.group(1)), e.group(1)
        per_pid_eng[pid][eng] += val
        total_eng[eng] += val
    per_pid = {pid: min(100.0, max(engs.values())) for pid, engs in per_pid_eng.items()}
    total = min(100.0, max(total_eng.values())) if total_eng else 0.0
    mem_pid: dict[int, int] = defaultdict(int)
    for inst, val in mem.items():
        m = _PID.search(inst)
        if m:
            mem_pid[int(m.group(1))] += int(val)
    return total, per_pid, dict(mem_pid)

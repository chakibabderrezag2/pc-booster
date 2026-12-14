"""Takes a snapshot of the system: totals, running programs grouped by exe, and suggestions."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import psutil

from . import winapi
from .config import Config, load_json, load_known_hogs, save_json
from .gpu import GpuMonitor
from .protection import name_rule, pid_rule
from .suggest import pick_suggestions


@dataclass
class ProcGroup:
    key: str                       # lower-case exe name, e.g. "chrome.exe"
    name: str                      # exe name as reported
    display: str = ""              # friendly name from the exe's version info
    company: str = ""
    exe: str = ""
    pids: list[int] = field(default_factory=list)
    stoppable_pids: list[int] = field(default_factory=list)
    ram: int = 0                   # working set, bytes
    stoppable_ram: int = 0
    cpu: float = 0.0               # % of the whole CPU (smoothed)
    gpu: float = 0.0               # % (busiest engine)
    gpu_mem: int = 0               # dedicated GPU memory, bytes
    has_window: bool = False
    is_foreground: bool = False
    last_used: float | None = None  # last time it was the foreground app
    protected: str | None = None   # reason it may not be stopped
    kept: bool = False
    score: int = 0
    reasons: list[str] = field(default_factory=list)
    suggested: bool = False
    windows: list[int] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.pids)


@dataclass
class Snapshot:
    ts: float
    ram_percent: float
    ram_used: int
    ram_total: int
    cpu_percent: float
    gpu_percent: float
    gpu_available: bool
    gpu_mem_used: int
    groups: list[ProcGroup]
    suggestions: list[ProcGroup]
    tracking_since: float

    def by_key(self) -> dict[str, ProcGroup]:
        return {g.key: g for g in self.groups}


class Collector:
    def __init__(self, config: Config):
        self.config = config
        self.gpu = GpuMonitor()
        self.hogs = load_known_hogs()
        self.ncpu = psutil.cpu_count() or 1
        self.windir = winapi.windows_dir()
        self.me = self._me()
        self._users: dict[tuple[int, float], str | None] = {}
        self._exes: dict[tuple[int, float], str] = {}
        self._cpu_avg: dict[str, float] = {}
        self._cpu_prev: dict[tuple[int, float], int] = {}
        self._last_mono = 0.0
        self._last_used_path = config.home / "last_seen.json"
        self.last_used: dict[str, float] = load_json(self._last_used_path, {})
        self._last_save = time.time()
        self.tracking_since = time.time()
        psutil.cpu_percent(None)

    @staticmethod
    def _me() -> str | None:
        try:
            return psutil.Process(os.getpid()).username()
        except Exception:
            return None

    def _proc_meta(self, pid: int, ctime: float) -> tuple[str, str | None]:
        """(exe path, username) for a process, looked up once per process lifetime."""
        k = (pid, ctime)
        if k not in self._exes:
            try:
                pr = psutil.Process(pid)
            except Exception:
                pr = None
            try:
                self._exes[k] = (pr.exe() or "") if pr else ""
            except Exception:
                self._exes[k] = ""
            try:
                self._users[k] = pr.username() if pr else None
            except Exception:
                self._users[k] = None
        return self._exes[k], self._users.get(k)

    def collect(self) -> Snapshot:
        now = time.time()
        mono = time.monotonic()
        vm = psutil.virtual_memory()
        cpu_total = psutil.cpu_percent(None)
        gpu_total, gpu_pid, gpu_mem_pid = self.gpu.sample()
        wins = winapi.windows_by_pid()
        fg = winapi.foreground_pid()
        keep = self.config.keep_set()
        groups: dict[str, ProcGroup] = {}
        alive: set[tuple[int, float]] = set()
        table = winapi.process_table()
        elapsed = mono - self._last_mono if self._last_mono else 0.0
        cpu_times: dict[tuple[int, float], int] = {}

        for pid, (name, rss, cpu_t, ctime) in table.items():
            if not name or pid == 0:
                continue
            key = name.lower()
            k = (pid, ctime)
            alive.add(k)
            exe, user = self._proc_meta(pid, ctime)
            cpu_times[k] = cpu_t
            prev = self._cpu_prev.get(k)
            cpu = ((cpu_t - prev) / 1e7 / elapsed / self.ncpu * 100) if prev is not None and elapsed > 0 else 0.0
            g = groups.get(key)
            if g is None:
                g = groups[key] = ProcGroup(key=key, name=name, exe=exe)
                g.protected = name_rule(name, exe, self.windir)
            elif not g.exe and exe:
                g.exe = exe
            g.pids.append(pid)
            g.ram += rss
            g.cpu += max(0.0, cpu)
            g.gpu += gpu_pid.get(pid, 0.0)
            g.gpu_mem += gpu_mem_pid.get(pid, 0)
            if pid in wins:
                g.has_window = True
                g.windows.extend(wins[pid])
            if pid == fg:
                g.is_foreground = True
            if g.protected is None and pid_rule(pid, user, self.me) is None:
                g.stoppable_pids.append(pid)
                g.stoppable_ram += rss

        # forget usernames of processes that are gone
        self._users = {k: v for k, v in self._users.items() if k in alive}
        self._exes = {k: v for k, v in self._exes.items() if k in alive}
        self._cpu_prev, self._last_mono = cpu_times, mono

        for g in groups.values():
            g.gpu = min(g.gpu, 100.0)
            prev = self._cpu_avg.get(g.key, g.cpu)
            g.cpu = self._cpu_avg[g.key] = min(100.0, prev * 0.6 + g.cpu * 0.4)
            if g.is_foreground:
                self.last_used[g.key] = now
            g.last_used = self.last_used.get(g.key)
            if g.last_used is not None and g.last_used < self.tracking_since:
                # seen in an earlier run: only trust it as "at least this long ago"
                g.last_used = max(g.last_used, self.tracking_since - 24 * 3600)
            g.kept = g.key in keep
            if g.protected is None and not g.stoppable_pids:
                g.protected = pid_rule(g.pids[0], None, self.me) if g.pids else "System process"
            g.display, g.company = winapi.file_info(g.exe) if g.exe else ("", "")
            if not g.display:
                g.display = g.name

        self._cpu_avg = {k: v for k, v in self._cpu_avg.items() if k in groups}
        if now - self._last_save > 60:
            self._last_save = now
            try:
                save_json(self._last_used_path, self.last_used)
            except OSError:
                pass

        glist = sorted(groups.values(), key=lambda g: g.ram, reverse=True)
        s = self.config.settings
        sugg = pick_suggestions(glist, now=now, tracking_since=self.tracking_since,
                                idle_minutes=s.idle_minutes, hogs=self.hogs)
        return Snapshot(
            ts=now, ram_percent=vm.percent, ram_used=vm.total - vm.available, ram_total=vm.total,
            cpu_percent=cpu_total, gpu_percent=gpu_total, gpu_available=self.gpu.available,
            gpu_mem_used=sum(gpu_mem_pid.values()), groups=glist, suggestions=sugg,
            tracking_since=self.tracking_since,
        )

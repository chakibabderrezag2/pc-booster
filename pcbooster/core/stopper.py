"""Stop programs safely: polite close for windows first, then terminate background processes."""
from __future__ import annotations

from dataclasses import dataclass, field

import psutil

from . import winapi
from .protection import SELF_PID, name_rule, pid_rule


@dataclass
class StopResult:
    name: str
    freed: int = 0                     # bytes of RAM released
    stopped: int = 0                   # processes that ended
    still_open: list[int] = field(default_factory=list)  # pids whose windows did not close (maybe "save?")
    denied: int = 0                    # access denied (needs admin)
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.stopped > 0 and not self.still_open and not self.denied


def _rss(p: psutil.Process) -> int:
    try:
        return p.memory_info().rss
    except Exception:
        return 0


def stop_group(group, *, me: str | None, windir: str, force: bool = False, grace: float = 5.0) -> StopResult:
    """Stop the stoppable processes of a ProcGroup.

    Programs with open windows get WM_CLOSE and `grace` seconds to exit; if any window is still open
    afterwards (e.g. an unsaved-changes prompt) they are left running and reported in `still_open`,
    unless force=True. Window-less processes are terminated, then killed if they do not exit.
    """
    res = StopResult(group.display or group.name)
    # Re-check the safety rules right before acting: the snapshot may be old.
    if name_rule(group.name, group.exe, windir):
        res.error = "Protected"
        return res
    procs: list[psutil.Process] = []
    for pid in group.stoppable_pids:
        if pid == SELF_PID:
            continue
        try:
            p = psutil.Process(pid)
            if p.name().lower() != group.key:
                continue  # pid was reused by another program
            try:
                user = p.username()
            except Exception:
                user = None
            if pid_rule(pid, user, me):
                continue
            procs.append(p)
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            res.denied += 1
    if not procs:
        if not res.denied:
            res.error = "Already closed"
        return res

    mem = {p.pid: _rss(p) for p in procs}
    pids = set(mem)
    windows = winapi.windows_by_pid()
    windowed = [p for p in procs if p.pid in windows]

    if windowed and not force:
        for p in windowed:
            for hwnd in windows[p.pid]:
                winapi.close_window(hwnd)
        gone, alive = psutil.wait_procs(windowed, timeout=grace)
        # Apps often exit all their helper processes once the main window closes.
        still = [p for p in alive if p.pid in winapi.windows_by_pid()]
        if still:
            res.still_open = [p.pid for p in still]
        skip = {p.pid for p in still}
        procs = [p for p in procs if p.pid not in skip]

    to_end = []
    for p in procs:
        try:
            if p.is_running():
                p.terminate()
                to_end.append(p)
        except psutil.NoSuchProcess:
            pass
        except psutil.AccessDenied:
            res.denied += 1
    _, alive = psutil.wait_procs(to_end, timeout=3)
    for p in alive:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
        except psutil.AccessDenied:
            res.denied += 1
    psutil.wait_procs(alive, timeout=2)

    for pid in pids:
        if not psutil.pid_exists(pid) or _gone(pid, group.key):
            res.stopped += 1
            res.freed += mem[pid]
    return res


def _gone(pid: int, key: str) -> bool:
    try:
        return psutil.Process(pid).name().lower() != key
    except psutil.NoSuchProcess:
        return True
    except Exception:
        return False

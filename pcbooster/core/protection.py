"""Rules that decide which processes may never be stopped."""
from __future__ import annotations

from ..i18n import tr

import os

from .config import load_protected

_P = load_protected()
SYSTEM_NAMES = frozenset(n.lower() for n in _P.get("system", []))
SECURITY_NAMES = frozenset(n.lower() for n in _P.get("security", []))
SHARED_NAMES = frozenset(n.lower() for n in _P.get("shared", []))
WINDIR_ALLOWED = frozenset(n.lower() for n in _P.get("windows_dir_allowed", []))
SELF_PID = os.getpid()


def name_rule(name: str, exe_path: str, windir: str = "c:\\windows\\") -> str | None:
    """Reason a program is protected because of what it is, or None."""
    n = name.lower()
    if n in SECURITY_NAMES:
        return tr("Security software")
    if n in SHARED_NAMES:
        return tr("Shared runtime other programs depend on")
    if n in SYSTEM_NAMES:
        return tr("Windows system process")
    p = (exe_path or "").lower()
    if not p:
        return tr("System process (no file path)")
    if p.startswith(windir) and n not in WINDIR_ALLOWED:
        return tr("Part of Windows")
    return None


def pid_rule(pid: int, username: str | None, me: str | None) -> str | None:
    """Reason a single process instance is protected because of who runs it, or None."""
    if pid in (0, 4):
        return tr("Windows kernel")
    if pid == SELF_PID:
        return tr("PC Booster itself")
    if username is None:
        return tr("Runs as SYSTEM or with higher rights")
    if me and username.lower() != me.lower():
        return tr("Runs as {user}", user=username)
    return None

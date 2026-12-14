"""Startup apps: read Run keys and Startup folders, and enable/disable them the way Task Manager does
(via the Explorer\\StartupApproved flags), so every change is reversible and shows up in Task Manager."""
from __future__ import annotations

import os
import shlex
import struct
import time
import winreg
from dataclasses import dataclass

from . import winapi

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN32 = r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"

HIVES = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}


@dataclass
class StartupEntry:
    name: str            # value name or shortcut file name
    command: str
    hive: str            # "HKCU" / "HKLM"
    kind: str            # "Run", "Run32" or "StartupFolder"
    enabled: bool
    exe: str = ""
    display: str = ""
    publisher: str = ""
    file_path: str = ""  # for StartupFolder entries

    @property
    def source(self) -> str:
        if self.kind == "StartupFolder":
            return "Startup folder (all users)" if self.hive == "HKLM" else "Startup folder"
        return f"Registry {self.hive}" + (" (32-bit)" if self.kind == "Run32" else "")

    @property
    def needs_admin(self) -> bool:
        return self.hive == "HKLM"

    @property
    def exe_name(self) -> str:
        return os.path.basename(self.exe).lower() if self.exe else ""


def is_enabled_flag(data: bytes | None) -> bool:
    """StartupApproved value: first byte even (02/06) = enabled, odd (03/07) = disabled. Missing = enabled."""
    if not data:
        return True
    return data[0] % 2 == 0


def make_flag(enabled: bool, now: float | None = None) -> bytes:
    if enabled:
        return bytes([2]) + bytes(11)
    # 03 00 00 00 + FILETIME of when it was disabled (what Task Manager writes)
    ft = int(((now or time.time()) + 11644473600) * 10_000_000)
    return bytes([3, 0, 0, 0]) + struct.pack("<Q", ft)


def exe_from_command(cmd: str) -> str:
    cmd = os.path.expandvars((cmd or "").strip())
    if not cmd:
        return ""
    if cmd.startswith('"'):
        end = cmd.find('"', 1)
        return cmd[1:end] if end > 0 else cmd.strip('"')
    low = cmd.lower()
    i = low.find(".exe")
    if i > 0:
        return cmd[: i + 4]
    try:
        return shlex.split(cmd, posix=False)[0]
    except ValueError:
        return cmd.split(" ")[0]


def _values(hive: int, path: str) -> dict[str, object]:
    out: dict[str, object] = {}
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out[name] = val
                i += 1
    except OSError:
        pass
    return out


def _startup_folders() -> dict[str, str]:
    appdata = os.environ.get("APPDATA", "")
    progdata = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    return {
        "HKCU": os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\Startup"),
        "HKLM": os.path.join(progdata, r"Microsoft\Windows\Start Menu\Programs\StartUp"),
    }


def _shortcut_target(path: str) -> tuple[str, str]:
    try:
        import win32com.client  # noqa: PLC0415
        sc = win32com.client.Dispatch("WScript.Shell").CreateShortcut(path)
        return sc.TargetPath or "", (sc.TargetPath + " " + sc.Arguments).strip()
    except Exception:
        return "", path


def list_entries() -> list[StartupEntry]:
    entries: list[StartupEntry] = []
    for hive_name, hive in HIVES.items():
        for kind, path in (("Run", RUN), ("Run32", RUN32)):
            if kind == "Run32" and hive_name == "HKCU":
                continue
            flags = _values(hive, f"{APPROVED}\\{kind}")
            for name, cmd in _values(hive, path).items():
                if not isinstance(cmd, str) or not name:
                    continue
                fl = flags.get(name)
                entries.append(StartupEntry(name, cmd, hive_name, kind,
                                            is_enabled_flag(fl if isinstance(fl, bytes) else None),
                                            exe=exe_from_command(cmd)))
        folder = _startup_folders()[hive_name]
        flags = _values(hive, f"{APPROVED}\\StartupFolder")
        try:
            files = os.listdir(folder)
        except OSError:
            files = []
        for fn in files:
            if fn.lower() == "desktop.ini":
                continue
            fp = os.path.join(folder, fn)
            exe, cmd = _shortcut_target(fp) if fn.lower().endswith(".lnk") else (fp, fp)
            fl = flags.get(fn)
            entries.append(StartupEntry(os.path.splitext(fn)[0], cmd, hive_name, "StartupFolder",
                                        is_enabled_flag(fl if isinstance(fl, bytes) else None),
                                        exe=exe, file_path=fp))
    for e in entries:
        desc, company = winapi.file_info(e.exe) if e.exe and os.path.exists(e.exe) else ("", "")
        e.display = desc or e.name
        e.publisher = company
    entries.sort(key=lambda e: e.display.lower())
    return entries


def set_enabled(entry: StartupEntry, enabled: bool) -> None:
    """Raises PermissionError when HKLM is not writable (needs admin)."""
    hive = HIVES[entry.hive]
    value_name = os.path.basename(entry.file_path) if entry.kind == "StartupFolder" else entry.name
    try:
        with winreg.CreateKeyEx(hive, f"{APPROVED}\\{entry.kind}", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, value_name, 0, winreg.REG_BINARY, make_flag(enabled))
    except PermissionError:
        raise
    except OSError as ex:
        if getattr(ex, "winerror", None) == 5:
            raise PermissionError("Administrator rights needed") from ex
        raise
    entry.enabled = enabled


# --- PC Booster's own "start with Windows" entry -------------------------------------------------
OWN_NAME = "PC Booster"


def get_self_startup() -> bool:
    return OWN_NAME in _values(winreg.HKEY_CURRENT_USER, RUN)


def set_self_startup(on: bool, command: str) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, OWN_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(k, OWN_NAME)
            except FileNotFoundError:
                pass

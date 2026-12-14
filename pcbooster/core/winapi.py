"""Small Windows helpers: visible windows, foreground app, file descriptions, admin check."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from functools import lru_cache

import win32api
import win32con
import win32gui
import win32process

_dwmapi = ctypes.WinDLL("dwmapi")
DWMWA_CLOAKED = 14


def _is_cloaked(hwnd: int) -> bool:
    val = wintypes.DWORD()
    res = _dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), DWMWA_CLOAKED, ctypes.byref(val), ctypes.sizeof(val))
    return res == 0 and val.value != 0


def is_app_window(hwnd: int) -> bool:
    """True for windows a user would see in the taskbar / Alt-Tab."""
    if not win32gui.IsWindowVisible(hwnd):
        return False
    if win32gui.GetWindow(hwnd, win32con.GW_OWNER):
        return False
    ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
    if ex & win32con.WS_EX_TOOLWINDOW:
        return False
    if not win32gui.GetWindowText(hwnd):
        return False
    return not _is_cloaked(hwnd)


def windows_by_pid() -> dict[int, list[int]]:
    """pid -> list of user-visible top-level window handles."""
    out: dict[int, list[int]] = {}

    def cb(hwnd, _):
        try:
            if is_app_window(hwnd):
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                out.setdefault(pid, []).append(hwnd)
        except Exception:  # nosec B110 - window closed while enumerating
            pass
        return True

    win32gui.EnumWindows(cb, None)
    return out


def foreground_pid() -> int | None:
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        return pid or None
    except Exception:
        return None


def close_window(hwnd: int) -> None:
    try:
        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
    except Exception:  # nosec B110 - window already gone
        pass


@lru_cache(maxsize=2048)
def file_info(path: str) -> tuple[str, str]:
    """(FileDescription, CompanyName) from an exe's version resource, or ('', '')."""
    if not path:
        return "", ""
    try:
        trans = win32api.GetFileVersionInfo(path, "\\VarFileInfo\\Translation")
        lang, cp = trans[0]
        base = "\\StringFileInfo\\%04X%04X\\" % (lang, cp)

        def get(key):
            try:
                return (win32api.GetFileVersionInfo(path, base + key) or "").strip()
            except Exception:
                return ""

        return get("FileDescription"), get("CompanyName")
    except Exception:
        return "", ""


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def windows_dir() -> str:
    try:
        return win32api.GetWindowsDirectory().lower().rstrip("\\") + "\\"
    except Exception:
        return "c:\\windows\\"


# --- fast process list: one NtQuerySystemInformation call for every process ---------------------
_ntdll = ctypes.WinDLL("ntdll")
_SystemProcessInformation = 5
_STATUS_INFO_LENGTH_MISMATCH = 0xC0000004
_buf_size = 1 << 20


def process_table() -> dict[int, tuple[str, int, int, float]]:
    """pid -> (image name, working set bytes, cpu time in 100 ns units, create time as epoch seconds).

    Same data Task Manager reads, for all processes in a single system call (x64 layout)."""
    global _buf_size
    import struct
    while True:
        buf = ctypes.create_string_buffer(_buf_size)
        ret_len = wintypes.ULONG()
        st = _ntdll.NtQuerySystemInformation(_SystemProcessInformation, buf, _buf_size, ctypes.byref(ret_len))
        st &= 0xFFFFFFFF
        if st == _STATUS_INFO_LENGTH_MISMATCH:
            _buf_size = max(_buf_size * 2, ret_len.value + (1 << 16))
            continue
        if st != 0:
            raise OSError(f"NtQuerySystemInformation failed: 0x{st:08X}")
        break
    raw = buf.raw
    out: dict[int, tuple[str, int, int, float]] = {}
    off = 0
    base = ctypes.addressof(buf)
    while True:
        nxt, = struct.unpack_from("<I", raw, off)
        create, user, kernel = struct.unpack_from("<qqq", raw, off + 32)
        name_len, = struct.unpack_from("<H", raw, off + 56)
        name_ptr, = struct.unpack_from("<Q", raw, off + 64)
        pid, = struct.unpack_from("<Q", raw, off + 80)
        wset, = struct.unpack_from("<Q", raw, off + 144)
        if name_ptr and name_len:
            name = raw[name_ptr - base: name_ptr - base + name_len].decode("utf-16-le", "replace")
        else:
            name = "System Idle Process" if pid == 0 else ""
        ctime = create / 1e7 - 11644473600 if create else 0.0
        out[int(pid)] = (name, int(wset), int(user + kernel), ctime)
        if not nxt:
            break
        off += nxt
    return out

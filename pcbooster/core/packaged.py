"""Microsoft Store (MSIX) support: detect packaging and use StartupTask for 'start with Windows'."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

TASK_ID = "PCBoosterStartup"   # must match AppxManifest.xml


def is_packaged() -> bool:
    """True when running from an MSIX package (Microsoft Store version)."""
    try:
        length = wintypes.UINT(0)
        rc = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
        return rc != 15700  # APPMODEL_ERROR_NO_PACKAGE
    except (AttributeError, OSError):
        return False


class _Run:
    """Run a WinRT async operation to completion (asyncio.run needs a coroutine, not the operation itself)."""
    @staticmethod
    def run(op):
        import asyncio

        async def wait():
            return await op
        return asyncio.run(wait())


def _task():
    from winrt.windows.applicationmodel import StartupTask  # only shipped/needed in the Store build
    return _Run.run(StartupTask.get_async(TASK_ID)), _Run


def get_startup_task_enabled() -> bool:
    try:
        task, _ = _task()
        return int(task.state) in (2, 4)  # Enabled, EnabledByPolicy
    except Exception:  # noqa: BLE001
        return False


def set_startup_task(on: bool) -> bool:
    """Returns the resulting state. Windows may refuse if the user disabled it in Task Manager."""
    try:
        task, asyncio = _task()
        if on:
            state = asyncio.run(task.request_enable_async())
            return int(state) in (2, 4)
        task.disable()
        return False
    except Exception:  # noqa: BLE001
        return False


def selftest() -> dict:
    """Checks used by the CI install test (PCBooster.exe --selftest OUT.json)."""
    out: dict = {"packaged": is_packaged()}
    try:
        task, asyncio = _task()
        out["startup_task_state"] = int(task.state)
        out["startup_task_enable_result"] = int(asyncio.run(task.request_enable_async()))
        task.disable()
        out["startup_task_after_disable"] = int(task.state)
    except Exception as e:  # noqa: BLE001
        out["startup_task_error"] = f"{type(e).__name__}: {e}"
    return out

"""Main window: header gauges, sidebar navigation, pages, tray icon, alerts and the stop flow."""
from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton,
                               QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

from ..core import startup, winapi
from ..core.config import Config
from ..core.stopper import stop_group
from ..core.suggest import fmt_bytes
from . import theme
from .boost_page import BoostPage
from .dashboard_page import DashboardPage
from .processes_page import ProcessesPage
from .settings_page import SettingsPage
from .startup_page import StartupPage
from .widgets import Gauge, muted, run_in_background
from .worker import CollectorThread

RUN_PY = Path(__file__).resolve().parents[2] / "run.py"
FROZEN = getattr(sys, "frozen", False)


def launch_target(*args: str) -> tuple[str, str]:
    """(program, parameters) that start PC Booster again: the .exe when packaged, else pythonw run.py."""
    extra = " ".join(args)
    if FROZEN:
        return sys.executable, extra
    pyw = Path(sys.executable).with_name("pythonw.exe")
    return str(pyw if pyw.exists() else sys.executable), f'"{RUN_PY}" {extra}'.strip()


class ConfirmStopDialog(QDialog):
    def __init__(self, groups, parent=None, heading="Stop these programs?"):
        super().__init__(parent)
        self.setWindowTitle("Confirm")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)
        h = QLabel(heading)
        h.setObjectName("pageTitle")
        lay.addWidget(h)
        lst = QListWidget()
        for g in groups:
            lst.addItem(QListWidgetItem(theme.icons().get(g.exe), f"{g.display}   ·   {fmt_bytes(g.stoppable_ram)}"))
        lst.setMaximumHeight(min(320, 40 + 34 * len(groups)))
        lay.addWidget(lst)
        total = sum(g.stoppable_ram for g in groups)
        lay.addWidget(QLabel(f"Frees about <b style='color:{theme.ACCENT}'>{fmt_bytes(total)}</b> of RAM."))
        if any(g.has_window for g in groups):
            lay.addWidget(muted("Programs with open windows are asked to close first. If one asks to save your work, "
                                "PC Booster leaves it open and tells you."))
        bb = QDialogButtonBox()
        ok = bb.addButton("Stop", QDialogButtonBox.AcceptRole)
        ok.setObjectName("danger")
        bb.addButton("Cancel", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class MainWindow(QMainWindow):
    def __init__(self, config: Config, start_hidden: bool = False):
        super().__init__()
        self.config = config
        self.snap = None
        self.busy = False
        self.quitting = False
        self.windir = winapi.windows_dir()
        try:
            self.me = psutil.Process(os.getpid()).username()
        except Exception:
            self.me = None
        self._high_since: float | None = None
        self._last_alert = 0.0
        self._tray_hint_shown = False
        self._msg_until = 0.0

        self.setWindowTitle("PC Booster")
        self.setWindowIcon(theme.app_icon())
        self.setMinimumSize(1000, 650)
        self.resize(1180, 760)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # sidebar
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(210)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 18, 12, 14)
        sl.setSpacing(4)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(theme.app_icon(36).pixmap(36, 36))
        brand.addWidget(logo)
        bt = QVBoxLayout()
        bt.setSpacing(0)
        t = QLabel("PC Booster")
        t.setObjectName("appTitle")
        st = QLabel("Free RAM · CPU · GPU")
        st.setObjectName("appSub")
        bt.addWidget(t)
        bt.addWidget(st)
        brand.addLayout(bt)
        brand.addStretch()
        sl.addLayout(brand)
        sl.addSpacing(18)
        self.nav = QButtonGroup(self)
        self.stack = QStackedWidget()
        names = ["⚡  Dashboard", "▤  Processes", "⏻  Startup", "🚀  Boost", "⚙  Settings"]
        self.nav_buttons = []
        for i, n in enumerate(names):
            b = QPushButton(n)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.nav.addButton(b, i)
            self.nav_buttons.append(b)
            sl.addWidget(b)
        sl.addStretch()
        self.admin_lbl = muted("Running as administrator" if winapi.is_admin() else "Standard user mode")
        sl.addWidget(self.admin_lbl)
        outer.addWidget(side)

        # main column: header + pages
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        header = QWidget()
        header.setObjectName("header")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(24, 10, 24, 10)
        hl.setSpacing(18)
        self.g_ram, self.g_cpu, self.g_gpu = Gauge("RAM"), Gauge("CPU"), Gauge("GPU")
        for g in (self.g_ram, self.g_cpu, self.g_gpu):
            hl.addWidget(g)
        hl.addSpacing(12)
        info = QVBoxLayout()
        info.setSpacing(4)
        self.h_title = QLabel("Checking your PC…")
        self.h_title.setStyleSheet("font-size: 13pt; font-weight: 700;")
        self.h_sub = muted("")
        info.addStretch()
        info.addWidget(self.h_title)
        info.addWidget(self.h_sub)
        info.addStretch()
        hl.addLayout(info, 1)
        col.addWidget(header)

        self.dashboard = DashboardPage()
        self.processes = ProcessesPage(config)
        self.startup = StartupPage()
        self.boost = BoostPage(config)
        self.settings = SettingsPage(config)
        for p in (self.dashboard, self.processes, self.startup, self.boost, self.settings):
            self.stack.addWidget(p)
        col.addWidget(self.stack, 1)
        cw = QWidget()
        cw.setLayout(col)
        outer.addWidget(cw, 1)
        self.statusBar().showMessage("Starting…")

        self.nav.idClicked.connect(self.stack.setCurrentIndex)
        self.nav_buttons[0].setChecked(True)

        # actions
        self.dashboard.stop_requested.connect(self.request_stop)
        self.dashboard.keep_requested.connect(self.set_keep)
        self.processes.stop_requested.connect(self.request_stop)
        self.processes.keep_requested.connect(self.set_keep)
        self.processes.add_to_profile.connect(self._add_to_profile)
        self.boost.apply_requested.connect(self.apply_profile)
        self.startup.restart_as_admin.connect(self.restart_as_admin)
        self.settings.changed.connect(lambda: self.collector.refresh_now.emit())
        self.settings.autostart_changed.connect(self.set_autostart)
        self.settings.test_alert.connect(lambda: self.send_alert(test=True))

        self._make_tray()

        # data
        self.collector = CollectorThread(config)
        self.collector.worker.snapshot.connect(self.on_snapshot)
        self.collector.worker.failed.connect(lambda tb: self.statusBar().showMessage("Refresh error: "
                                                                                     + tb.strip().splitlines()[-1]))
        self.settings.interval_changed.connect(lambda _s: self.collector.interval.emit(self._interval()))
        self.collector.start()
        if config.settings.start_with_windows:
            self.set_autostart(True)  # keep the command up to date if the folder moved

        if start_hidden:
            self.collector.interval.emit(self._interval())
        else:
            self.show()

    # ------------------------------------------------------------------ tray
    def _make_tray(self):
        self.tray = QSystemTrayIcon(theme.app_icon(), self)
        self.tray.setToolTip("PC Booster")
        m = QMenu()
        m.addAction("Open PC Booster", self.show_page_dashboard)
        self.tray_sugg = m.addAction("No suggestions yet", self.show_page_dashboard)
        self.tray_profiles = m.addMenu("Apply Boost profile")
        self.tray_profiles.aboutToShow.connect(self._fill_tray_profiles)
        m.addSeparator()
        m.addAction("Quit", self.quit)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: self.show_page_dashboard()
                                    if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self.tray.messageClicked.connect(self.show_page_dashboard)
        self.tray.show()

    def _fill_tray_profiles(self):
        self.tray_profiles.clear()
        for n in sorted(self.config.profiles):
            self.tray_profiles.addAction(n, lambda n=n: (self.show_window(), self.apply_profile(n)))
        if not self.config.profiles:
            a = self.tray_profiles.addAction("(no profiles)")
            a.setEnabled(False)

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def show_page_dashboard(self):
        self.show_window()
        self.nav_buttons[0].click()

    # ------------------------------------------------------------------ data
    def on_snapshot(self, snap):
        self.snap = snap
        gb = 1024 ** 3
        self.g_ram.set(snap.ram_percent, f"{snap.ram_used / gb:.1f} / {snap.ram_total / gb:.1f} GB")
        self.g_cpu.set(snap.cpu_percent, f"{psutil.cpu_count()} threads")
        self.g_gpu.set(snap.gpu_percent, f"{fmt_bytes(snap.gpu_mem_used)} VRAM" if snap.gpu_available else "no data",
                       na=not snap.gpu_available)
        n = len(snap.suggestions)
        free = sum(g.stoppable_ram for g in snap.suggestions)
        if snap.ram_percent >= 85:
            self.h_title.setText("Your RAM is almost full")
        elif snap.ram_percent >= 60:
            self.h_title.setText("RAM use is moderate")
        else:
            self.h_title.setText("Your PC has room to breathe")
        self.h_sub.setText(f"{n} program{'s' if n != 1 else ''} can be stopped to free ~{fmt_bytes(free)}." if n
                           else "Nothing to stop right now.")
        self.tray.setToolTip(f"PC Booster · RAM {snap.ram_percent:.0f}% · CPU {snap.cpu_percent:.0f}%"
                             + (f" · {n} suggestion{'s' if n != 1 else ''}" if n else ""))
        self.tray_sugg.setText(f"{n} suggestion{'s' if n != 1 else ''} (~{fmt_bytes(free)})" if n
                               else "No suggestions right now")
        self.dashboard.update_snapshot(snap)
        self.processes.update_snapshot(snap)
        self.boost.update_snapshot(snap)
        self.startup.update_running(snap)
        if not self.busy and time.time() >= self._msg_until:
            self.statusBar().showMessage(f"Updated {time.strftime('%H:%M:%S')} · {len(snap.groups)} programs running")
        self._check_alert(snap)

    def _check_alert(self, snap):
        s = self.config.settings
        if not s.alerts_enabled or snap.ram_percent < s.alert_threshold:
            self._high_since = None
            return
        now = time.time()
        if self._high_since is None:
            self._high_since = now
        if now - self._high_since >= s.alert_seconds and now - self._last_alert >= s.alert_cooldown_min * 60:
            self.send_alert()

    def send_alert(self, test=False):
        self._last_alert = time.time()
        snap = self.snap
        if snap is None:
            return
        top = snap.suggestions[:3]
        body = f"RAM is at {snap.ram_percent:.0f}%."
        if top:
            body += (f" You can free ~{fmt_bytes(sum(g.stoppable_ram for g in snap.suggestions))} by stopping "
                     + ", ".join(g.display for g in top) + ("…" if len(snap.suggestions) > 3 else "") + ".")
        body += " Click to review."
        self.tray.showMessage("PC Booster" + (" (test)" if test else ""), body, theme.app_icon(), 10000)

    # ------------------------------------------------------------------ actions
    def notify(self, msg: str, seconds: int = 6):
        self._msg_until = time.time() + seconds
        self.statusBar().showMessage(msg, seconds * 1000)

    def set_keep(self, key: str, keep: bool):
        self.config.set_keep(key, keep)
        self.settings.reload_keep()
        name = self.snap.by_key()[key].display if self.snap and key in self.snap.by_key() else key
        self.notify(f"'{name}' will {'never be suggested' if keep else 'be suggested again'}.", 6)
        self.collector.refresh_now.emit()

    def _add_to_profile(self, profile: str, key: str):
        self.boost.add_program(profile, key)
        self.notify(f"Added {key} to '{profile}'.", 5)

    def apply_profile(self, name: str):
        if not self.snap:
            return
        by = self.snap.by_key()
        progs = self.config.profiles.get(name, [])
        keys = [p for p in progs if p in by and not by[p].protected and by[p].stoppable_pids]
        if not keys:
            QMessageBox.information(self, f"Boost: {name}", "None of the programs in this profile are running.")
            return
        self.request_stop(keys, heading=f"Apply '{name}': stop these programs?")

    def request_stop(self, keys: list, heading: str = "Stop these programs?"):
        if self.busy or not self.snap:
            return
        by = self.snap.by_key()
        groups = [by[k] for k in keys if k in by and not by[k].protected and by[k].stoppable_pids]
        if not groups:
            QMessageBox.information(self, "Nothing to stop", "These programs are protected or already closed.")
            return
        if ConfirmStopDialog(groups, self, heading).exec() != QDialog.Accepted:
            return
        self._run_stop(groups, force=False)

    def _run_stop(self, groups, force: bool):
        self.busy = True
        self.statusBar().showMessage(f"Stopping {len(groups)} program{'s' if len(groups) != 1 else ''}…")
        QApplication.setOverrideCursor(Qt.BusyCursor)

        def work():
            return groups, [stop_group(g, me=self.me, windir=self.windir, force=force) for g in groups]

        run_in_background(work, self._stopped)

    def _stopped(self, result):
        QApplication.restoreOverrideCursor()
        self.busy = False
        if isinstance(result, Exception):
            QMessageBox.warning(self, "Stop failed", str(result))
            return
        groups, results = result
        freed = sum(r.freed for r in results)
        stopped = [r.name for r in results if r.stopped]
        msg = f"Stopped {len(stopped)} program{'s' if len(stopped) != 1 else ''} · freed ~{fmt_bytes(freed)} of RAM"
        denied = [r.name for r in results if r.denied]
        if denied:
            msg += f" · {', '.join(denied)} needs administrator rights"
        self.notify(msg, 12)
        if freed:
            self.tray.showMessage("PC Booster", msg, theme.app_icon(), 5000)
        open_groups = [g for g, r in zip(groups, results) if r.still_open]
        if open_groups:
            names = ", ".join(g.display for g in open_groups)
            ans = QMessageBox.question(
                self, "Still open",
                f"{names} did not close. It may be asking you to save your work.\n\n"
                "Check its window first. Force stop it anyway? Unsaved work will be lost.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans == QMessageBox.Yes:
                self._run_stop(open_groups, force=True)
                return
        self.collector.refresh_now.emit()

    def set_autostart(self, on: bool):
        exe, params = launch_target("--minimized")
        try:
            startup.set_self_startup(on, f'"{exe}" {params}')
        except OSError as ex:
            QMessageBox.warning(self, "Start with Windows", f"Could not change it: {ex}")

    def restart_as_admin(self):
        exe, params = launch_target("--replace")
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        if rc > 32:
            self.quit()

    # ------------------------------------------------------------------ window
    def _interval(self):
        s = self.config.settings.refresh_seconds
        return s if self.isVisible() else max(s, 5)  # slower while hidden in the tray

    def showEvent(self, e):
        super().showEvent(e)
        if hasattr(self, "collector"):
            self.collector.interval.emit(self._interval())
            self.collector.refresh_now.emit()

    def hideEvent(self, e):
        super().hideEvent(e)
        if hasattr(self, "collector"):
            self.collector.interval.emit(self._interval())

    def closeEvent(self, e: QCloseEvent):
        if self.quitting:
            e.accept()
            return
        e.ignore()
        self.hide()
        if not self._tray_hint_shown:
            self._tray_hint_shown = True
            self.tray.showMessage("PC Booster is still running",
                                  "It keeps watching your RAM from the tray. Right-click the tray icon to quit.",
                                  theme.app_icon(), 4000)

    def quit(self):
        self.quitting = True
        self.tray.hide()
        self.collector.shutdown()
        QApplication.quit()

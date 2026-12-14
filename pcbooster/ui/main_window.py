"""Main window: header gauges, sidebar navigation, pages, tray icon, alerts and the stop flow."""
from __future__ import annotations

from ..i18n import ltr, tr

import ctypes
import os
import sys
import time
from pathlib import Path

import psutil
from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent, QFont, QFontMetrics
from PySide6.QtWidgets import (QApplication, QButtonGroup, QDialog, QDialogButtonBox, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton,
                               QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

from ..core import packaged, startup, winapi
from ..core.config import Config
from ..core.stopper import stop_group
from ..core.suggest import fmt_bytes
from . import theme
from ..core.activity import ActivityLog
from .activity_page import ActivityPage
from .boost_page import BoostPage
from .dashboard_page import DashboardPage
from .processes_page import ProcessesPage
from .settings_page import SettingsPage
from .startup_page import StartupPage
from .widgets import InfoBar, MetricTile, animations_enabled, muted, run_in_background, secondary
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
    def __init__(self, groups, parent=None, heading=None):
        super().__init__(parent)
        self.setWindowTitle("PC Booster")
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 18)
        lay.setSpacing(12)
        h = QLabel(heading or tr("End these programs?"))
        h.setStyleSheet("font-size: 14pt; font-weight: 600;")
        lay.addWidget(h)
        total = sum(g.stoppable_ram for g in groups)
        lay.addWidget(secondary(tr("This frees about {size} of memory. You can open them again any time.", size=fmt_bytes(total))))
        lst = QListWidget()
        lst.setIconSize(QSize(18, 18))
        for g in groups:
            lst.addItem(QListWidgetItem(theme.icons().get(g.exe), f"{g.display}  —  {fmt_bytes(g.stoppable_ram)}"))
        lst.setMaximumHeight(min(300, 24 + 38 * len(groups)))
        lay.addWidget(lst)
        if any(g.has_window for g in groups):
            lay.addWidget(muted(tr("Open windows are asked to close first. If a program asks to save your work, it "
                                   "stays open and PC Booster tells you.")))
        row = QHBoxLayout()
        row.addStretch()
        ok = QPushButton(tr("End task") if len(groups) == 1 else tr("End tasks ({n})", n=len(groups)))
        ok.setObjectName("accent")
        ok.setDefault(True)
        cancel = QPushButton(tr("Cancel"))
        for b in (ok, cancel):
            b.setMinimumWidth(110)
            row.addWidget(b)
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        lay.addLayout(row)

    def showEvent(self, e):
        super().showEvent(e)
        theme.apply_dark_titlebar(self.winId())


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
        self.setMinimumSize(1080, 680)
        self.resize(1240, 800)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # navigation pane (like Windows Settings)
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(232)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(10, 12, 10, 12)
        sl.setSpacing(2)
        brand = QHBoxLayout()
        brand.setContentsMargins(8, 0, 0, 0)
        logo = QLabel()
        logo.setPixmap(theme.app_icon(20).pixmap(20, 20))
        brand.addWidget(logo)
        t = QLabel("PC Booster")
        t.setObjectName("appTitle")
        brand.addWidget(t)
        brand.addStretch()
        sl.addLayout(brand)
        sl.addSpacing(16)
        self.nav = QButtonGroup(self)
        self.stack = QStackedWidget()
        items = [(theme.G.HOME, tr("Home")), (theme.G.APPS, tr("Processes")), (theme.G.POWER, tr("Startup apps")),
                 (theme.G.ROCKET, tr("Boost")), ("\ue81c", tr("Activity")), (theme.G.SETTINGS, tr("Settings"))]
        self.nav_buttons = []
        for i, (g, n) in enumerate(items):
            b = QPushButton(f"   {n}")
            b.setIcon(theme.glyph_icon(g, theme.TEXT, 16))
            b.setIconSize(QSize(16, 16))
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.nav.addButton(b, i)
            self.nav_buttons.append(b)
            sl.addWidget(b)
        # Wide enough for the longest label (e.g. French "Applications de démarrage"), bold when selected.
        self.nav_buttons[0].ensurePolished()
        bold = QFont(self.nav_buttons[0].font())
        bold.setBold(True)
        fm = QFontMetrics(bold)
        need = max(fm.horizontalAdvance(b.text()) for b in self.nav_buttons) + 16 + 12 + 24 + 20
        side.setFixedWidth(max(232, need))
        sl.addStretch()
        self.admin_lbl = muted(tr("Administrator") if winapi.is_admin() else tr("Standard user"), wrap=False)
        self.admin_lbl.setContentsMargins(10, 0, 0, 0)
        sl.addWidget(self.admin_lbl)
        outer.addWidget(side)

        # content surface: live tiles + info bar + pages
        content = QWidget()
        content.setObjectName("content")
        col = QVBoxLayout(content)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        header = QWidget()
        header.setObjectName("transparent")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(36, 22, 36, 0)
        hl.setSpacing(10)
        self.t_cpu = MetricTile(tr("CPU"), theme.CPU_COLOR)
        self.t_ram = MetricTile(tr("Memory"), theme.RAM_COLOR)
        self.t_gpu = MetricTile(tr("GPU"), theme.GPU_COLOR)
        for tile in (self.t_cpu, self.t_ram, self.t_gpu):
            hl.addWidget(tile)
        col.addWidget(header)
        self.infobar = InfoBar()
        ib = QHBoxLayout()
        ib.setContentsMargins(36, 10, 36, 0)
        ib.addWidget(self.infobar)
        col.addLayout(ib)
        self.dashboard = DashboardPage()
        self.processes = ProcessesPage(config)
        self.startup = StartupPage()
        self.boost = BoostPage(config)
        self.settings = SettingsPage(config)
        self.activity = ActivityLog(config.home)
        self.activity_page = ActivityPage(self.activity)
        self.startup.activity = self.activity
        self.startup.activity_changed.connect(self.activity_page.reload)
        self.activity_page.changed.connect(self.startup.reload)
        for p in (self.dashboard, self.processes, self.startup, self.boost, self.activity_page, self.settings):
            self.stack.addWidget(p)
        col.addWidget(self.stack, 1)
        outer.addWidget(content, 1)
        self.statusBar().showMessage("Starting…")
        self.statusBar().setSizeGripEnabled(False)

        self.nav.idClicked.connect(self.go_to_page)
        self._last_page = 0
        self.packaged = packaged.is_packaged()
        if self.packaged:
            # Store (MSIX) version: registry writes are redirected into the app's private copy, so changing other
            # apps' startup would not really work there. Hide the page instead of pretending.
            self.nav_buttons[2].hide()
        self.nav_buttons[0].setChecked(True)

        # actions
        self.t_cpu.clicked.connect(lambda: self.open_processes(sort=2))
        self.t_ram.clicked.connect(lambda: self.open_processes(sort=1))
        self.t_gpu.clicked.connect(lambda: self.open_processes(sort=3))
        self.dashboard.details_requested.connect(lambda k: self.open_processes(key=k))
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
        self.settings.language_changed.connect(self.ask_restart_for_language)

        self._make_tray()

        # data
        self.collector = CollectorThread(config)
        self.collector.worker.snapshot.connect(self.on_snapshot)
        self.collector.worker.failed.connect(lambda tb: self.statusBar().showMessage(tr("Refresh error:") + " "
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
        m.addAction(tr("Open PC Booster"), self.show_page_dashboard)
        self.tray_sugg = m.addAction(tr("No suggestions yet"), self.show_page_dashboard)
        self.tray_profiles = m.addMenu(tr("Apply Boost profile"))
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
            self.tray_profiles.addAction(tr(n), lambda n=n: (self.show_window(), self.apply_profile(n)))
        if not self.config.profiles:
            a = self.tray_profiles.addAction(tr("(no profiles)"))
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
        self.t_cpu.set(snap.cpu_percent, tr("{n} logical processors", n=psutil.cpu_count()))
        self.t_ram.set(snap.ram_percent, tr("{used} of {total} GB", used=f"{snap.ram_used / gb:.1f}", total=f"{snap.ram_total / gb:.1f}"))
        self.t_gpu.set(snap.gpu_percent, tr("{size} dedicated", size=fmt_bytes(snap.gpu_mem_used)) if snap.gpu_available
                       else tr("Not available"), na=not snap.gpu_available)
        n = len(snap.suggestions)
        free = sum(g.stoppable_ram for g in snap.suggestions)
        self.tray.setToolTip(f"PC Booster · RAM {snap.ram_percent:.0f}% · CPU {snap.cpu_percent:.0f}%"
                             + (" · " + tr("Suggestions: {n}", n=n) if n else ""))
        self.tray_sugg.setText(tr("Suggestions: {n} (~{size})", n=n, size=fmt_bytes(free)) if n
                               else tr("No suggestions right now"))
        self.dashboard.update_snapshot(snap)
        self.processes.update_snapshot(snap)
        self.boost.update_snapshot(snap)
        self.startup.update_running(snap)
        if not self.busy and time.time() >= self._msg_until:
            self.statusBar().showMessage(tr("Updated {time} · Programs running: {n}", time=time.strftime('%H:%M:%S'),
                                             n=len(snap.groups)))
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
        body = tr("Memory is at {n}%.", n=f"{snap.ram_percent:.0f}")
        if top:
            body += " " + tr("You can free about {size} by ending: {names}.",
                             size=fmt_bytes(sum(g.stoppable_ram for g in snap.suggestions)),
                             names=", ".join(g.display for g in top) + ("…" if len(snap.suggestions) > 3 else ""))
        body += " " + tr("Click to review.")
        self.tray.showMessage("PC Booster" + (" " + tr("(test)") if test else ""), body, theme.app_icon(), 10000)

    # ------------------------------------------------------------------ actions
    def notify(self, msg: str, seconds: int = 6, kind: str = "success"):
        self.infobar.show_message(msg, kind, seconds)

    def open_processes(self, key: str | None = None, sort: int | None = None):
        self.nav_buttons[1].click()
        if sort is not None:
            self.processes.sort_by(sort)
        if key:
            self.processes.select_key(key)

    def set_keep(self, key: str, keep: bool):
        self.config.set_keep(key, keep)
        g = self.snap.by_key().get(key) if self.snap else None
        self.activity.add("keep" if keep else "unkeep", g.display if g else key, key)
        self.activity_page.reload()
        self.settings.reload_keep()
        name = self.snap.by_key()[key].display if self.snap and key in self.snap.by_key() else key
        self.notify(tr("'{name}' will never be suggested.", name=name) if keep
                    else tr("'{name}' will be suggested again.", name=name), 6)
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
            self.notify(tr("None of the programs in '{name}' are running right now.", name=tr(name)), 6, "info")
            return
        self.request_stop(keys, heading=tr("Boost for {name}: end these programs?", name=tr(name)))

    def request_stop(self, keys: list, heading: str | None = None):
        if self.busy or not self.snap:
            return
        by = self.snap.by_key()
        groups = [by[k] for k in keys if k in by and not by[k].protected and by[k].stoppable_pids]
        if not groups:
            self.notify(tr("These programs are protected or already closed."), 6, "info")
            return
        if ConfirmStopDialog(groups, self, heading).exec() != QDialog.Accepted:
            return
        self._run_stop(groups, force=False)

    def _run_stop(self, groups, force: bool):
        self.busy = True
        self.statusBar().showMessage(tr("Ending programs: {n}…", n=len(groups)))
        QApplication.setOverrideCursor(Qt.BusyCursor)

        def work():
            return groups, [stop_group(g, me=self.me, windir=self.windir, force=force) for g in groups]

        run_in_background(work, self._stopped)

    def _stopped(self, result):
        QApplication.restoreOverrideCursor()
        self.busy = False
        if isinstance(result, Exception):
            QMessageBox.warning(self, tr("Stop failed"), str(result))
            return
        groups, results = result
        for g, r in zip(groups, results):
            if r.stopped:
                self.activity.add("end", r.name, tr("freed {size}", size=fmt_bytes(r.freed)) + "  ·  " + ltr(g.exe or g.name))
        self.activity_page.reload()
        freed = sum(r.freed for r in results)
        stopped = [r.name for r in results if r.stopped]
        msg = tr("Programs ended: {n}. Memory freed: about {size}.", n=len(stopped), size=fmt_bytes(freed))
        denied = [r.name for r in results if r.denied]
        if denied:
            msg += " · " + tr("Needs administrator rights: {names}", names=", ".join(denied))
        self.notify(msg, 10, "warning" if denied and not stopped else "success")
        if freed:
            self.tray.showMessage("PC Booster", msg, theme.app_icon(), 5000)
        open_groups = [g for g, r in zip(groups, results) if r.still_open]
        if open_groups:
            names = ", ".join(g.display for g in open_groups)
            ans = QMessageBox.question(
                self, tr("Still open"),
                tr("{names} did not close. It may be asking you to save your work.", names=names) + "\n\n"
                + tr("Check its window first. Force stop it anyway? Unsaved work will be lost."),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans == QMessageBox.Yes:
                self._run_stop(open_groups, force=True)
                return
        self.collector.refresh_now.emit()

    def set_autostart(self, on: bool):
        if getattr(self, "packaged", False):
            ok = packaged.set_startup_task(on)
            if on and not ok:
                self.notify(tr("Windows didn't allow starting with Windows. Check Settings > Apps > Startup."), 8,
                            "warning")
            return
        exe, params = launch_target("--minimized")
        try:
            startup.set_self_startup(on, f'"{exe}" {params}')
        except OSError as ex:
            QMessageBox.warning(self, tr("Start with Windows"), tr("Could not change it: {error}", error=ex))

    def ask_restart_for_language(self, _code: str):
        if QMessageBox.question(self, "PC Booster", tr("Restart PC Booster now to change the language?"),
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) == QMessageBox.Yes:
            exe, params = launch_target("--replace")
            ctypes.windll.shell32.ShellExecuteW(None, "open", exe, params, None, 1)

    def go_to_page(self, i: int):
        """Switch page with a short slide-and-fade. A picture of the old page is animated, not the live widgets,
        so tables and lists stay fast. Skipped when Windows animation effects are off."""
        if i == self.stack.currentIndex():
            return
        if not (animations_enabled() and self.isVisible()):
            self.stack.setCurrentIndex(i)
            return
        shot = QLabel(self.stack)
        shot.setPixmap(self.stack.currentWidget().grab())
        shot.setGeometry(self.stack.rect())
        self.stack.setCurrentIndex(i)
        new = self.stack.currentWidget()
        shot.show()
        shot.raise_()
        fx = QGraphicsOpacityEffect(shot)
        shot.setGraphicsEffect(fx)
        fade = QPropertyAnimation(fx, b"opacity", shot, duration=200, startValue=1.0, endValue=0.0,
                                  easingCurve=QEasingCurve.OutCubic)
        d = -24 if i > self._last_page else 24
        if self.layoutDirection() == Qt.RightToLeft:
            d = -d
        slide = QPropertyAnimation(new, b"pos", new, duration=220, startValue=QPoint(-d, 0), endValue=QPoint(0, 0),
                                   easingCurve=QEasingCurve.OutCubic)
        fade.finished.connect(shot.deleteLater)
        fade.start()
        slide.start()
        self._last_page = i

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
        theme.apply_dark_titlebar(self.winId())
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
            self.tray.showMessage(tr("PC Booster is still running"),
                                  tr("It keeps watching your memory from the tray. Right-click the tray icon to quit."),
                                  theme.app_icon(), 4000)

    def quit(self):
        self.quitting = True
        self.tray.hide()
        self.collector.shutdown()
        QApplication.quit()

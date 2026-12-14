"""Startup page: programs that start with Windows, with reversible on/off switches."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..core import startup, winapi
from ..core.protection import name_rule
from ..core.suggest import fmt_bytes
from . import theme
from .widgets import muted, run_in_background, title


class StartupPage(QWidget):
    restart_as_admin = Signal()

    def __init__(self):
        super().__init__()
        self.entries: list[startup.StartupEntry] = []
        self.running: dict[str, int] = {}
        self.admin = winapi.is_admin()
        self.windir = winapi.windows_dir()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(title("Startup apps"))
        top.addStretch()
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setObjectName("ghost")
        top.addWidget(self.refresh_btn)
        lay.addLayout(top)
        lay.addWidget(muted("Programs that start automatically with Windows. Turning one off does not uninstall it: "
                            "it just won't start next time (same switch as Task Manager's Startup tab)."))
        self.banner = QWidget()
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel("🔒  Some entries are for all users and need administrator rights to change.")
        lbl.setObjectName("banner")
        bl.addWidget(lbl, 1)
        adm = QPushButton("Restart as admin")
        bl.addWidget(adm)
        adm.clicked.connect(self.restart_as_admin.emit)
        self.banner.setVisible(False)
        lay.addWidget(self.banner)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Starts", "Program", "Publisher", "Running now", "Source", "Command"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setTextElideMode(Qt.ElideMiddle)
        self.table.setWordWrap(False)
        h = self.table.horizontalHeader()
        for c, w in enumerate([70, 250, 170, 100, 150]):
            self.table.setColumnWidth(c, w)
        h.setSectionResizeMode(5, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)
        self.status = muted("")
        lay.addWidget(self.status)
        self.refresh_btn.clicked.connect(self.reload)
        self._loaded = False

    def showEvent(self, e):
        super().showEvent(e)
        if not self._loaded:
            self.reload()

    def reload(self):
        self._loaded = True
        self.status.setText("Loading…")
        run_in_background(startup.list_entries, self._fill)

    def update_running(self, snap):
        self.running = {g.key: g.ram for g in snap.groups}
        for r, e in enumerate(self.entries):
            it = self.table.item(r, 3)
            if it:
                it.setText(self._running_text(e))

    def _running_text(self, e):
        ram = self.running.get(e.exe_name)
        return fmt_bytes(ram) if ram else "No"

    def _fill(self, entries):
        if isinstance(entries, Exception):
            self.status.setText(f"Could not read startup apps: {entries}")
            return
        self.entries = entries
        self.table.setRowCount(len(entries))
        locked_any = False
        for r, e in enumerate(entries):
            sw = QCheckBox()
            sw.setChecked(e.enabled)
            prot = name_rule(e.exe_name, e.exe, self.windir) if e.exe else None
            locked = e.needs_admin and not self.admin
            locked_any |= locked
            if prot:
                sw.setEnabled(False)
                sw.setToolTip(f"Kept on: {prot}")
            elif locked:
                sw.setEnabled(False)
                sw.setToolTip("Needs administrator rights")
            sw.toggled.connect(lambda on, entry=e, box=sw: self._toggle(entry, on, box))
            cell = QWidget()
            cl = QHBoxLayout(cell)
            cl.setContentsMargins(12, 0, 0, 0)
            cl.addWidget(sw)
            self.table.setCellWidget(r, 0, cell)
            name = QTableWidgetItem(theme.icons().get(e.exe if e.exe and os.path.exists(e.exe) else ""),
                                    e.display + ("  🔒" if prot or locked else ""))
            name.setToolTip(e.command)
            self.table.setItem(r, 1, name)
            self.table.setItem(r, 2, QTableWidgetItem(e.publisher or "—"))
            self.table.setItem(r, 3, QTableWidgetItem(self._running_text(e)))
            self.table.setItem(r, 4, QTableWidgetItem(e.source))
            cmd = QTableWidgetItem(e.command)
            cmd.setToolTip(e.command)
            cmd.setForeground(Qt.gray)
            self.table.setItem(r, 5, cmd)
        self.banner.setVisible(locked_any)
        on = sum(e.enabled for e in entries)
        self.status.setText(f"{len(entries)} startup entries · {on} on · {len(entries) - on} off")

    def _toggle(self, entry, on, box):
        try:
            startup.set_enabled(entry, on)
        except PermissionError:
            box.blockSignals(True)
            box.setChecked(not on)
            box.blockSignals(False)
            QMessageBox.warning(self, "Administrator rights needed",
                                f"'{entry.display}' starts for all users. Restart PC Booster as administrator "
                                "to change it.")
            return
        except OSError as ex:
            box.blockSignals(True)
            box.setChecked(not on)
            box.blockSignals(False)
            QMessageBox.warning(self, "Could not change startup", str(ex))
            return
        on_count = sum(e.enabled for e in self.entries)
        self.status.setText(f"'{entry.display}' will {'start' if on else 'no longer start'} with Windows · "
                            f"{on_count} of {len(self.entries)} on")

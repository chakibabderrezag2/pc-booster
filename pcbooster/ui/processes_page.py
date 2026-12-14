"""Processes page: every running program, grouped by exe, sortable and searchable."""
from __future__ import annotations

import os
import subprocess  # nosec B404 - only used to open Explorer with a fixed, full path
import time

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLineEdit, QMenu,
                               QPushButton, QTableView, QVBoxLayout, QWidget)

from ..core.suggest import MB, fmt_bytes
from . import theme
from .widgets import muted, title

COLS = ["Program", "RAM", "CPU", "GPU", "GPU memory", "Window", "Last used", "Status"]
SORT_ROLE = Qt.UserRole + 1


def last_used_text(g, now: float) -> str:
    if g.is_foreground:
        return "Now"
    if g.last_used:
        m = int((now - g.last_used) / 60)
        return "Just now" if m < 1 else f"{m} min ago" if m < 60 else f"{m // 60} h {m % 60} min ago"
    return "Not seen yet" if g.has_window else "Background"


def status_text(g) -> str:
    if g.protected:
        return f"🔒 {g.protected}"
    if g.is_foreground:
        return "In use"
    if g.kept:
        return "★ Always keep"
    if g.suggested:
        return "⚡ Can be stopped"
    return ""


def open_in_explorer(path: str) -> None:
    """Show a file in Explorer. Full path to explorer.exe, no shell, path passed as one argument."""
    if not path or not os.path.isfile(path):
        return
    explorer = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe")
    subprocess.Popen([explorer, "/select,", os.path.normpath(path)])  # nosec B603


class ProcessModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows: list = []
        self.index_of: dict[str, int] = {}
        self.now = time.time()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(COLS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return COLS[section]
        if orientation == Qt.Horizontal and role == Qt.TextAlignmentRole and 1 <= section <= 4:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def data(self, idx, role=Qt.DisplayRole):
        if not idx.isValid():
            return None
        g, c = self.rows[idx.row()], idx.column()
        if role == Qt.DisplayRole:
            if c == 0:
                return g.display + (f"  ({g.count})" if g.count > 1 else "")
            if c == 1:
                return f"{g.ram / MB:,.0f} MB"
            if c == 2:
                return f"{g.cpu:.1f}%"
            if c == 3:
                return f"{g.gpu:.1f}%" if g.gpu >= 0.05 else "0%"
            if c == 4:
                return fmt_bytes(g.gpu_mem) if g.gpu_mem else "—"
            if c == 5:
                return "Yes" if g.has_window else "No"
            if c == 6:
                return last_used_text(g, self.now)
            if c == 7:
                return status_text(g)
        elif role == SORT_ROLE:
            return [g.display.lower(), g.ram, g.cpu, g.gpu, g.gpu_mem, int(g.has_window),
                    -(g.last_used or 0) if not g.is_foreground else -1e12, status_text(g)][c]
        elif role == Qt.DecorationRole and c == 0:
            return theme.icons().get(g.exe)
        elif role == Qt.TextAlignmentRole and 1 <= c <= 4:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        elif role == Qt.ForegroundRole:
            if c == 7:
                return QColor(theme.MUTED if g.protected else theme.AMBER if g.suggested else theme.ACCENT)
            if g.protected:
                return QColor("#a3a8b8")
        elif role == Qt.ToolTipRole:
            lines = [g.name, g.exe or "(no path)"]
            if g.company:
                lines.append(g.company)
            if g.reasons:
                lines += ["", "Why it can be stopped:"] + [f"• {r}" for r in g.reasons]
            if g.protected:
                lines += ["", f"Protected: {g.protected}"]
            return "\n".join(lines)
        return None

    def update_groups(self, groups, now: float):
        self.now = now
        new = {g.key: g for g in groups}
        # remove rows that are gone (from the bottom up)
        for i in range(len(self.rows) - 1, -1, -1):
            if self.rows[i].key not in new:
                self.beginRemoveRows(QModelIndex(), i, i)
                self.rows.pop(i)
                self.endRemoveRows()
        self.index_of = {g.key: i for i, g in enumerate(self.rows)}
        for i, g in enumerate(self.rows):
            self.rows[i] = new[g.key]
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, len(COLS) - 1))
        added = [g for k, g in new.items() if k not in self.index_of]
        if added:
            n = len(self.rows)
            self.beginInsertRows(QModelIndex(), n, n + len(added) - 1)
            self.rows.extend(added)
            self.endInsertRows()
        self.index_of = {g.key: i for i, g in enumerate(self.rows)}


class ProcessFilter(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.text = ""
        self.show_protected = True
        self.setSortRole(SORT_ROLE)
        self.setDynamicSortFilter(True)

    def set_text(self, t: str):
        self.text = t.lower().strip()
        self.invalidateFilter()

    def set_show_protected(self, on: bool):
        self.show_protected = on
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        g = self.sourceModel().rows[row]
        if not self.show_protected and g.protected:
            return False
        if self.text and self.text not in g.display.lower() and self.text not in g.key:
            return False
        return True


class ProcessesPage(QWidget):
    stop_requested = Signal(list)          # list of group keys
    keep_requested = Signal(str, bool)
    add_to_profile = Signal(str, str)      # profile, key

    def __init__(self, config):
        super().__init__()
        self.config = config
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(title("Running programs"))
        top.addStretch()
        self.summary = muted("", wrap=False)
        top.addWidget(self.summary)
        lay.addLayout(top)

        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search programs…")
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search, 1)
        self.show_prot = QCheckBox("Show protected")
        self.show_prot.setChecked(True)
        bar.addWidget(self.show_prot)
        self.stop_btn = QPushButton("Stop selected")
        self.stop_btn.setObjectName("danger")
        self.stop_btn.setEnabled(False)
        bar.addWidget(self.stop_btn)
        lay.addLayout(bar)

        self.model = ProcessModel()
        self.proxy = ProcessFilter()
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(1, Qt.DescendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        h = self.table.horizontalHeader()
        for c, w in zip(range(0, 7), [260, 95, 70, 70, 100, 70, 110]):
            h.setSectionResizeMode(c, QHeaderView.Interactive)
            self.table.setColumnWidth(c, w)
        h.setSectionResizeMode(7, QHeaderView.Stretch)
        lay.addWidget(self.table, 1)

        self.search.textChanged.connect(self.proxy.set_text)
        self.show_prot.toggled.connect(self.proxy.set_show_protected)
        self.table.customContextMenuRequested.connect(self._menu)
        self.table.selectionModel().selectionChanged.connect(self._sel_changed)
        self.stop_btn.clicked.connect(lambda: self.stop_requested.emit(self.selected_keys(stoppable=True)))

    def selected(self):
        rows = {self.proxy.mapToSource(i).row() for i in self.table.selectionModel().selectedRows()}
        return [self.model.rows[r] for r in sorted(rows) if r < len(self.model.rows)]

    def selected_keys(self, stoppable=False):
        return [g.key for g in self.selected() if not stoppable or (not g.protected and g.stoppable_pids)]

    def _sel_changed(self, *_):
        self.stop_btn.setEnabled(bool(self.selected_keys(stoppable=True)))

    def update_snapshot(self, snap):
        self.model.update_groups(snap.groups, snap.ts)
        self.summary.setText(f"{len(snap.groups)} programs · {sum(g.count for g in snap.groups)} processes")
        self._sel_changed()

    def _menu(self, pos):
        sel = self.selected()
        if not sel:
            return
        g = sel[0]
        m = QMenu(self)
        stoppable = [x for x in sel if not x.protected and x.stoppable_pids]
        a = QAction(f"Stop {g.display}" if len(sel) == 1 else f"Stop {len(stoppable)} programs", m)
        a.setEnabled(bool(stoppable))
        a.triggered.connect(lambda: self.stop_requested.emit([x.key for x in stoppable]))
        m.addAction(a)
        if g.protected:
            info = QAction(f"🔒 {g.protected}", m)
            info.setEnabled(False)
            m.addAction(info)
        m.addSeparator()
        k = QAction("Remove from 'Always keep'" if g.kept else "Always keep (never suggest)", m)
        k.triggered.connect(lambda: self.keep_requested.emit(g.key, not g.kept))
        m.addAction(k)
        pm = m.addMenu("Add to Boost profile")
        for name in sorted(self.config.profiles):
            act = pm.addAction(name)
            act.triggered.connect(lambda _=False, n=name: [self.add_to_profile.emit(n, x.key) for x in sel])
        pm.setEnabled(bool(self.config.profiles))
        m.addSeparator()
        o = QAction("Open file location", m)
        o.setEnabled(bool(g.exe))
        o.triggered.connect(lambda: open_in_explorer(g.exe))
        m.addAction(o)
        m.exec(self.table.viewport().mapToGlobal(pos))

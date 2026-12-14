"""Processes page: every running program, grouped by exe, sortable and searchable."""
from __future__ import annotations

from ..i18n import ltr, tr

import os
import subprocess  # nosec B404 - only used to open Explorer with a fixed, full path
import time

from PySide6.QtCore import QAbstractTableModel, QItemSelectionModel, QModelIndex, QSize, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QMenu, QPushButton, QScrollArea, QTableView, QVBoxLayout, QWidget)

from ..core.suggest import MB, fmt_bytes, fmt_minutes
from . import theme
from .widgets import icon_button, muted, title

_lock = None


def LOCK_ICON():
    global _lock
    if _lock is None:
        _lock = theme.glyph_icon(theme.G.LOCK, theme.TEXT3, 12)
    return _lock


COLS = ["Name", "Memory", "CPU", "GPU", "GPU memory", "Window", "Last used", "Status"]
SORT_ROLE = Qt.UserRole + 1


def last_used_text(g, now: float) -> str:
    if g.is_foreground:
        return "Now"
    if g.last_used:
        m = int((now - g.last_used) / 60)
        return tr("Just now") if m < 1 else tr("{time} ago", time=fmt_minutes(m))
    return tr("Not seen yet") if g.has_window else tr("Background")


def status_text(g) -> str:
    if g.protected:
        return tr("Protected") + f" · {g.protected}"
    if g.is_foreground:
        return tr("In use")
    if g.kept:
        return tr("Always keep")
    if g.suggested:
        return tr("Can be ended")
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
            return tr(COLS[section])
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
                return ltr(f"{g.ram / MB:,.0f} MB")
            if c == 2:
                return f"{g.cpu:.1f}%"
            if c == 3:
                return f"{g.gpu:.1f}%" if g.gpu >= 0.05 else "0%"
            if c == 4:
                return fmt_bytes(g.gpu_mem) if g.gpu_mem else "—"
            if c == 5:
                return tr("Yes") if g.has_window else tr("No")
            if c == 6:
                return last_used_text(g, self.now)
            if c == 7:
                return status_text(g)
        elif role == SORT_ROLE:
            return [g.display.lower(), g.ram, g.cpu, g.gpu, g.gpu_mem, int(g.has_window),
                    -(g.last_used or 0) if not g.is_foreground else -1e12, status_text(g)][c]
        elif role == Qt.DecorationRole and c == 0:
            return theme.icons().get(g.exe)
        elif role == Qt.DecorationRole and c == 7 and g.protected:
            return LOCK_ICON()
        elif role == Qt.TextAlignmentRole and 1 <= c <= 4:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        elif role == Qt.ForegroundRole:
            if c == 7:
                return QColor(theme.TEXT3 if g.protected else theme.AMBER if g.suggested else theme.TEXT2)
            if g.protected:
                return QColor(theme.TEXT3)
        elif role == Qt.ToolTipRole:
            lines = [g.name, ltr(g.exe) or tr("(no path)")]
            if g.company:
                lines.append(g.company)
            if g.reasons:
                lines += ["", tr("Why it can be ended:")] + [f"• {r}" for r in g.reasons]
            if g.protected:
                lines += ["", tr("Protected") + f": {g.protected}"]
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


class DetailsPane(QFrame):
    """Right-hand panel with everything about the selected program, and its actions."""
    stop = Signal(str)
    keep = Signal(str, bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.setFixedWidth(290)
        self.key = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("transparent")
        inner.setFixedWidth(282)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(18, 18, 18, 16)
        lay.setSpacing(10)
        top = QHBoxLayout()
        self.icon = QLabel()
        self.icon.setFixedSize(QSize(36, 36))
        top.addWidget(self.icon)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.name = QLabel()
        self.name.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.name.setWordWrap(True)
        self.company = muted("", wrap=True)
        names.addWidget(self.name)
        names.addWidget(self.company)
        top.addLayout(names, 1)
        lay.addLayout(top)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        self.vals = {}
        for i, k in enumerate(["Memory", "CPU", "GPU", "GPU memory", "Processes", "Window", "Last used"]):
            grid.addWidget(muted(tr(k), wrap=False), i, 0)
            v = QLabel()
            v.setMinimumHeight(20)
            v.setAlignment(Qt.AlignRight)
            grid.addWidget(v, i, 1)
            self.vals[k] = v
        lay.addLayout(grid)
        lay.addWidget(muted(tr("Why it can be ended"), wrap=False))
        self.reasons = QLabel()
        self.reasons.setWordWrap(True)
        self.reasons.setStyleSheet(f"color: {theme.TEXT2};")
        lay.addWidget(self.reasons)
        self.path = muted("", wrap=False)
        self.path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.path.setStyleSheet("font-size: 8.5pt;")
        lay.addWidget(self.path)
        lay.addStretch()
        self.end_btn = QPushButton(tr("End task"))
        self.end_btn.setObjectName("accent")
        self.keep_btn = icon_button(theme.G.PIN, tr("Always keep"))
        self.open_btn = icon_button(theme.G.FOLDER)
        self.open_btn.setToolTip(tr("Open file location"))
        lay.addWidget(self.end_btn)
        brow = QHBoxLayout()
        brow.addWidget(self.keep_btn, 1)
        brow.addWidget(self.open_btn)
        lay.addLayout(brow)
        self.end_btn.clicked.connect(lambda: self.key and self.stop.emit(self.key))
        self.keep_btn.clicked.connect(lambda: self.key and self.keep.emit(self.key, not self._kept))
        self.open_btn.clicked.connect(lambda: open_in_explorer(self._exe))
        self._kept, self._exe = False, ""
        self.show_group(None, 0)

    def show_group(self, g, now):
        if g is None:
            self.key = None
            return
        self.key = g.key
        self._kept, self._exe = g.kept, g.exe
        self.icon.setPixmap(theme.icons().get(g.exe).pixmap(32, 32))
        self.name.setText(g.display)
        self.company.setText(g.company or g.name)
        if g.protected:
            st, col = tr("Protected") + f": {g.protected}", theme.TEXT3
        elif g.is_foreground:
            st, col = tr("You are using this program right now"), theme.TEXT2
        elif g.kept:
            st, col = tr("On your Always keep list"), theme.TEXT2
        elif g.suggested:
            st, col = tr("Can be ended to free memory"), theme.AMBER
        else:
            st, col = tr("Running normally"), theme.TEXT2
        self.status.setText(st)
        self.status.setStyleSheet(f"color: {col};")
        self.vals["Memory"].setText(fmt_bytes(g.ram))
        self.vals["CPU"].setText(f"{g.cpu:.1f}%")
        self.vals["GPU"].setText(f"{g.gpu:.1f}%")
        self.vals["GPU memory"].setText(fmt_bytes(g.gpu_mem) if g.gpu_mem else "—")
        self.vals["Processes"].setText(str(g.count))
        self.vals["Window"].setText(tr("Open") if g.has_window else tr("None (background)"))
        self.vals["Last used"].setText(last_used_text(g, now))
        self.reasons.setText("\n".join(f"• {r}" for r in g.reasons) if g.reasons else tr("Not suggested."))
        path = g.exe or tr("No file path (system process)")
        self.path.setText(self.path.fontMetrics().elidedText(path, Qt.ElideMiddle, 240))
        self.path.setToolTip(path)
        self.end_btn.setEnabled(not g.protected and bool(g.stoppable_pids))
        self.keep_btn.setText("  " + (tr("Don't keep") if g.kept else tr("Always keep")))
        self.open_btn.setEnabled(bool(g.exe))


class ProcessesPage(QWidget):
    stop_requested = Signal(list)          # list of group keys
    keep_requested = Signal(str, bool)
    add_to_profile = Signal(str, str)      # profile, key

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.now = 0.0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 26, 36, 20)
        lay.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(title(tr("Processes")))
        top.addStretch()
        self.summary = muted("", wrap=False)
        top.addWidget(self.summary)
        lay.addLayout(top)

        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Type a name to search"))
        self.search.setClearButtonEnabled(True)
        self.search.addAction(theme.glyph_icon(theme.G.SEARCH, theme.TEXT3, 14), QLineEdit.LeadingPosition)
        self.search.setMaximumWidth(360)
        bar.addWidget(self.search)
        bar.addStretch()
        self.show_prot = QCheckBox(tr("Show Windows processes"))
        self.show_prot.setChecked(False)
        bar.addWidget(self.show_prot)
        self.stop_btn = QPushButton(tr("End task"))
        self.stop_btn.setMinimumWidth(100)
        self.stop_btn.setEnabled(False)
        bar.addWidget(self.stop_btn)
        lay.addLayout(bar)

        self.model = ProcessModel()
        self.proxy = ProcessFilter()
        self.proxy.set_show_protected(False)
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(1, Qt.DescendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setShowGrid(False)
        self.table.setMouseTracking(True)
        self.table.setWordWrap(False)
        self.table.setIconSize(QSize(18, 18))
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c, w in zip(range(1, 8), [96, 66, 66, 100, 76, 112, 190]):
            h.setSectionResizeMode(c, QHeaderView.Interactive)
            # wide enough for the translated header (French and Arabic words are longer)
            self.table.setColumnWidth(c, max(w, h.fontMetrics().horizontalAdvance(tr(COLS[c])) + 30))
        h.setMinimumSectionSize(50)
        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self.table, 1)
        self.details = DetailsPane()
        self.details.hide()
        body.addWidget(self.details)
        lay.addLayout(body, 1)

        self.search.textChanged.connect(self.proxy.set_text)
        self.show_prot.toggled.connect(self.proxy.set_show_protected)
        self.table.customContextMenuRequested.connect(self._menu)
        self.table.selectionModel().selectionChanged.connect(self._sel_changed)
        self.stop_btn.clicked.connect(lambda: self.stop_requested.emit(self.selected_keys(stoppable=True)))
        self.details.stop.connect(lambda k: self.stop_requested.emit([k]))
        self.details.keep.connect(self.keep_requested.emit)

    def selected(self):
        rows = {self.proxy.mapToSource(i).row() for i in self.table.selectionModel().selectedRows()}
        return [self.model.rows[r] for r in sorted(rows) if r < len(self.model.rows)]

    def selected_keys(self, stoppable=False):
        return [g.key for g in self.selected() if not stoppable or (not g.protected and g.stoppable_pids)]

    def _sel_changed(self, *_):
        sel = self.selected()
        n = len(self.selected_keys(stoppable=True))
        self.stop_btn.setEnabled(bool(n))
        self.stop_btn.setText(tr("End tasks ({n})", n=n) if n > 1 else tr("End task"))
        self.details.show_group(sel[0] if sel else None, self.now)
        self.details.setVisible(bool(sel))
        for c in (4, 5, 6):
            self.table.setColumnHidden(c, bool(sel))

    def select_key(self, key: str):
        """Select and reveal one program (used by Home and the tiles)."""
        g = next((x for x in self.model.rows if x.key == key), None)
        if g and g.protected and not self.show_prot.isChecked():
            self.show_prot.setChecked(True)
        self.search.clear()
        row = self.model.index_of.get(key)
        if row is None:
            return
        idx = self.proxy.mapFromSource(self.model.index(row, 0))
        if idx.isValid():
            self.select_row(idx.row())
            self.table.scrollTo(idx, QAbstractItemView.PositionAtCenter)

    def select_row(self, row: int):
        """Select one table row. QTableView.selectRow() selects nothing in right-to-left layouts (Arabic),
        so go through the selection model instead."""
        idx = self.proxy.index(row, 0)
        if idx.isValid():
            self.table.selectionModel().setCurrentIndex(
                idx, QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)

    def sort_by(self, column: int):
        self.table.sortByColumn(column, Qt.DescendingOrder)

    def update_snapshot(self, snap):
        self.now = snap.ts
        self.model.update_groups(snap.groups, snap.ts)
        self.summary.setText(tr("Programs: {n} · Processes: {p}", n=len(snap.groups), p=sum(g.count for g in snap.groups)))
        sel = self.selected()
        if sel:
            self.details.show_group(sel[0], self.now)
        n = len(self.selected_keys(stoppable=True))
        self.stop_btn.setEnabled(bool(n))

    def _menu(self, pos):
        sel = self.selected()
        if not sel:
            return
        g = sel[0]
        m = QMenu(self)
        stoppable = [x for x in sel if not x.protected and x.stoppable_pids]
        a = QAction(theme.glyph_icon("\ue711"), tr("End task") if len(sel) == 1 else tr("End tasks ({n})", n=len(stoppable)), m)
        a.setEnabled(bool(stoppable))
        a.triggered.connect(lambda: self.stop_requested.emit([x.key for x in stoppable]))
        m.addAction(a)
        if g.protected:
            info = QAction(theme.glyph_icon(theme.G.LOCK, theme.TEXT3), tr("Protected") + f": {g.protected}", m)
            info.setEnabled(False)
            m.addAction(info)
        m.addSeparator()
        k = QAction(theme.glyph_icon(theme.G.PIN), tr("Remove from Always keep") if g.kept else tr("Always keep"), m)
        k.triggered.connect(lambda: self.keep_requested.emit(g.key, not g.kept))
        m.addAction(k)
        pm = m.addMenu(theme.glyph_icon(theme.G.ROCKET), tr("Add to Boost profile"))
        for name in sorted(self.config.profiles):
            act = pm.addAction(tr(name))
            act.triggered.connect(lambda _=False, n=name: [self.add_to_profile.emit(n, x.key) for x in sel])
        pm.setEnabled(bool(self.config.profiles))
        m.addSeparator()
        o = QAction(theme.glyph_icon(theme.G.FOLDER), tr("Open file location"), m)
        o.setEnabled(bool(g.exe))
        o.triggered.connect(lambda: open_in_explorer(g.exe))
        m.addAction(o)
        m.exec(self.table.viewport().mapToGlobal(pos))

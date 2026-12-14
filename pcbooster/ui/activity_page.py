"""Activity: everything PC Booster changed, newest first, with Undo for startup changes."""
from __future__ import annotations

from ..i18n import ltr, tr

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..core import startup
from ..core.activity import ActivityLog
from . import theme
from .widgets import icon_button, muted, secondary, title

LABELS = {
    "end": (theme.G.STOP, "Ended"),
    "startup_off": (theme.G.POWER, "Turned off at startup"),
    "startup_on": (theme.G.POWER, "Turned on at startup"),
    "keep": (theme.G.PIN, "Added to Always keep"),
    "unkeep": (theme.G.PIN, "Removed from Always keep"),
}


class ActivityPage(QWidget):
    changed = Signal()   # something was undone

    def __init__(self, log: ActivityLog):
        super().__init__()
        self.log = log
        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 26, 36, 20)
        lay.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(title(tr("Activity")))
        top.addStretch()
        clear = icon_button(theme.G.DELETE, tr("Clear history"), "subtle")
        top.addWidget(clear)
        lay.addLayout(top)
        lay.addWidget(secondary(tr("Everything PC Booster has changed on this PC. Startup changes can be undone here. "
                                   "Ended programs can simply be opened again.")))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr("When"), tr("What"), tr("Program"), ""])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for c, w in enumerate([120, 220]):
            self.table.setColumnWidth(c, w)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(3, 110)
        lay.addWidget(self.table, 1)
        self.empty = muted(tr("Nothing yet. When you end a program or change a startup app, it shows up here."))
        lay.addWidget(self.empty)
        clear.clicked.connect(self._clear)
        self.reload()

    def reload(self):
        entries = list(reversed(self.log.entries))
        self.table.setRowCount(len(entries))
        self.empty.setVisible(not entries)
        for r, e in enumerate(entries):
            glyph, label = LABELS.get(e.kind, (theme.G.INFO, e.kind))
            label = tr(label)
            self.table.setItem(r, 0, QTableWidgetItem(e.when))
            self.table.setItem(r, 1, QTableWidgetItem(theme.glyph_icon(glyph, theme.TEXT2, 14), label))
            it = QTableWidgetItem(e.name + (f"  ·  {e.detail}" if e.detail else ""))
            it.setToolTip(e.detail or e.name)
            self.table.setItem(r, 2, it)
            if e.can_undo:
                b = QPushButton(tr("Undo"))
                b.clicked.connect(lambda _=False, entry=e: self._undo(entry))
                cell = QWidget()
                cl = QHBoxLayout(cell)
                cl.setContentsMargins(4, 2, 8, 2)
                cl.addWidget(b)
                self.table.setCellWidget(r, 3, cell)
            else:
                self.table.removeCellWidget(r, 3)
                self.table.setItem(r, 3, QTableWidgetItem(tr("Undone") if e.undone else ""))

    def _undo(self, e):
        u = e.undo
        entry = startup.StartupEntry(u.get("name", ""), "", u.get("hive", "HKCU"), u.get("kind", "Run"),
                                     not u.get("enabled", True), file_path=u.get("file_path", ""))
        try:
            startup.set_enabled(entry, u.get("enabled", True))
        except PermissionError:
            QMessageBox.warning(self, tr("Administrator rights needed"),
                                tr("This startup entry is for all users. Restart PC Booster as administrator to undo it."))
            return
        except OSError as ex:
            QMessageBox.warning(self, tr("Could not undo"), str(ex))
            return
        self.log.mark_undone(e)
        self.reload()
        self.changed.emit()

    def _clear(self):
        if QMessageBox.question(self, tr("Clear history"), tr("Clear the activity history? This doesn't undo anything.")) \
                == QMessageBox.Yes:
            self.log.clear()
            self.reload()

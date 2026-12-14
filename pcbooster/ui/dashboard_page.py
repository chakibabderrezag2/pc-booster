"""Home: what can be ended right now, why, and how much it frees. Rows can be ticked and ended together."""
from __future__ import annotations

from ..i18n import ltr, tr

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
                               QWidget)

from ..core.config import load_known_hogs
from ..core.insight import merged, top_users
from ..core.suggest import fmt_bytes
from . import theme
from .widgets import RingGauge, card, glyph_label, icon_button, muted, secondary, section, title


class SuggestionRow(QFrame):
    end = Signal(str)
    keep = Signal(str)
    details = Signal(str)
    toggled = Signal()

    def __init__(self, g):
        super().__init__()
        self.setObjectName("row")
        self.key = g.key
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(14)
        self.check = QCheckBox()
        self.check.setObjectName("select")
        self.check.setChecked(True)
        self.check.setToolTip(tr("Include in 'End selected'"))
        self.check.toggled.connect(self.toggled.emit)
        lay.addWidget(self.check)
        icon = QLabel()
        icon.setFixedSize(QSize(28, 28))
        icon.setPixmap(theme.icons().get(g.exe).pixmap(24, 24))
        lay.addWidget(icon)
        mid = QVBoxLayout()
        mid.setSpacing(2)
        self.name = QLabel()
        self.why = secondary("", wrap=True)
        self.why.setStyleSheet("font-size: 9pt;")
        mid.addWidget(self.name)
        mid.addWidget(self.why)
        lay.addLayout(mid, 1)
        self.ram = QLabel()
        self.ram.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.ram.setMinimumWidth(80)
        self.ram.setStyleSheet("font-size: 11pt; font-weight: 600;")
        lay.addWidget(self.ram)
        kb = QPushButton(tr("Keep"))
        kb.setObjectName("link")
        kb.setToolTip(tr("Never suggest this program again"))
        eb = QPushButton(tr("End task"))
        eb.setMinimumWidth(92)
        lay.addWidget(kb)
        lay.addWidget(eb)
        kb.clicked.connect(lambda: self.keep.emit(self.key))
        eb.clicked.connect(lambda: self.end.emit(self.key))
        self.refresh(g)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.details.emit(self.key)

    def refresh(self, g):
        n = (f"  <span style='color:{theme.TEXT3}; font-size:9pt'>{tr('Processes: {n}', n=g.count)}</span>"
             if g.count > 1 else "")
        self.name.setText(f"<b>{g.display}</b>{n}")
        self.why.setText("  ·  ".join(g.reasons))
        self.ram.setText(fmt_bytes(g.stoppable_ram))
        self.setToolTip(f"{g.name}\n{ltr(g.exe)}\n" + tr("Click for details"))


KIND = {"memory": ("Memory", theme.RAM_COLOR), "cpu": ("CPU", theme.CPU_COLOR), "gpu": ("GPU", theme.GPU_COLOR)}  # tr() at use


class TopRow(QFrame):
    """One 'biggest user' line: which program, how much, why, and what to do."""
    details = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("row")
        self.setCursor(Qt.PointingHandCursor)
        self.key = ""
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(14)
        self.bar = QFrame()
        self.bar.setFixedSize(4, 40)
        lay.addWidget(self.bar, 0, Qt.AlignVCenter)
        self.kind = QLabel()
        self.kind.setMinimumWidth(64)
        self.kind.setStyleSheet(f"color: {theme.TEXT2};")
        lay.addWidget(self.kind, 0, Qt.AlignTop)
        self.icon = QLabel()
        self.icon.setFixedSize(QSize(28, 28))
        lay.addWidget(self.icon, 0, Qt.AlignTop)
        mid = QVBoxLayout()
        mid.setSpacing(2)
        self.name = QLabel()
        self.why = secondary("", wrap=True)
        self.why.setStyleSheet("font-size: 9pt;")
        self.advice = muted("", wrap=True)
        self.advice.setStyleSheet("font-size: 9pt;")
        for lb in (self.why, self.advice):
            lb.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.MinimumExpanding)
        mid.addWidget(self.name)
        mid.addWidget(self.why)
        mid.addWidget(self.advice)
        lay.addLayout(mid, 1)
        self.value = QLabel()
        self.value.setAlignment(Qt.AlignRight | Qt.AlignTop)
        self.value.setStyleSheet("font-size: 11pt; font-weight: 600;")
        lay.addWidget(self.value, 0, Qt.AlignTop)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.key:
            self.details.emit(self.key)

    def show_top(self, ts):
        t = ts[0]
        g = t.group
        self.key = g.key
        colors = [KIND[x.kind][1] for x in ts]
        stops = ", ".join(f"stop:{i / len(colors):.2f} {c}, stop:{(i + 1) / len(colors) - 0.001:.3f} {c}"
                          for i, c in enumerate(colors))
        self.bar.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, {stops}); border-radius: 2px;")
        self.kind.setText("\n".join(tr(KIND[x.kind][0]) for x in ts))
        self.icon.setPixmap(theme.icons().get(g.exe).pixmap(24, 24))
        self.name.setText(f"<b>{g.display or g.name}</b>")
        self.value.setText("\n".join(x.value for x in ts))
        self.why.setText(t.why)
        self.advice.setText(t.advice)
        self.setToolTip(f"{g.name}\n{ltr(g.exe) or tr('No file path (system process)')}\n" + tr("Click for details"))


class DashboardPage(QWidget):
    stop_requested = Signal(list)
    keep_requested = Signal(str, bool)
    details_requested = Signal(str)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 26, 36, 20)
        lay.setSpacing(14)
        lay.addWidget(title(tr("Home")))

        hero = card()
        hero.setObjectName("hero")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(20, 16, 20, 16)
        hl.setSpacing(16)
        self.gauge = RingGauge(tr("Memory"), 96)   # 3D-looking memory ring
        hl.addWidget(self.gauge)
        txt = QVBoxLayout()
        txt.setSpacing(2)
        self.headline = QLabel(tr("Checking what's running…"))
        self.headline.setStyleSheet("font-size: 14pt; font-weight: 600;")
        self.subline = secondary(tr("PC Booster looks for programs that use memory, CPU or graphics while "
                                    "you're not using them."))
        txt.addWidget(self.headline)
        txt.addWidget(self.subline)
        hl.addLayout(txt, 1)
        self.end_sel = QPushButton(tr("End selected"))
        self.end_sel.setObjectName("accent")
        self.end_sel.setMinimumHeight(34)
        self.end_sel.setEnabled(False)
        hl.addWidget(self.end_sel, 0, Qt.AlignVCenter)
        lay.addWidget(hero)

        lay.addWidget(section(tr("Using your PC the most")))
        self.hogs = load_known_hogs()
        self.top_rows = []
        for _ in range(3):
            r = TopRow()
            r.details.connect(self.details_requested.emit)
            r.hide()
            lay.addWidget(r)
            self.top_rows.append(r)

        row = QHBoxLayout()
        row.addWidget(section(tr("Suggested")))
        row.addSpacing(8)
        self.select_all = QPushButton(tr("Select all"))
        self.select_all.setObjectName("link")
        self.select_none = QPushButton(tr("Select none"))
        self.select_none.setObjectName("link")
        row.addWidget(self.select_all)
        row.addWidget(self.select_none)
        row.addStretch()
        row.addWidget(muted(tr("Nothing ends until you click. Windows and security programs are protected."), wrap=False))
        lay.addLayout(row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_w = QWidget()
        self.list_w.setObjectName("transparent")
        self.list_l = QVBoxLayout(self.list_w)
        self.list_l.setContentsMargins(0, 0, 4, 0)
        self.list_l.setSpacing(4)
        self.empty = QLabel(tr("Nothing to end right now. Your PC isn't running anything heavy in the background."))
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet(f"color: {theme.TEXT3}; padding: 40px;")
        self.empty.hide()
        self.list_l.addWidget(self.empty)
        self.list_l.addStretch()
        self.scroll.setWidget(self.list_w)
        lay.addWidget(self.scroll, 1)

        self.rows: dict[str, SuggestionRow] = {}
        self.ram_of: dict[str, int] = {}
        self.ram_percent = 0.0
        self.end_sel.clicked.connect(lambda: self.stop_requested.emit(self.selected()))
        self.select_all.clicked.connect(lambda: self._select(True))
        self.select_none.clicked.connect(lambda: self._select(False))

    def selected(self) -> list[str]:
        return [k for k, r in self.rows.items() if r.check.isChecked()]

    def _select(self, on: bool):
        for r in self.rows.values():
            r.check.setChecked(on)

    def _update_header(self):
        self.gauge.set(self.ram_percent)
        n_all = len(self.rows)
        sel = self.selected()
        total = sum(self.ram_of.get(k, 0) for k in sel)
        if n_all:
            self.headline.setText(tr("You can free about {size} of memory", size=fmt_bytes(sum(self.ram_of.values()))))
            self.subline.setText(tr("Programs in the background or not used for a while: {n}. Memory in use: {p}%.",
                                    n=n_all, p=f"{self.ram_percent:.0f}"))
        else:
            self.headline.setText(tr("Your PC is in good shape"))
            self.subline.setText(tr("Memory in use: {p}%. Nothing worth ending right now.", p=f"{self.ram_percent:.0f}"))
        self.end_sel.setText(tr("End selected ({n})", n=len(sel)) + f"  ·  {fmt_bytes(total)}" if sel else tr("End selected"))
        self.end_sel.setEnabled(bool(sel))
        self.select_all.setVisible(n_all > 0)
        self.select_none.setVisible(n_all > 0)

    def update_snapshot(self, snap):
        tops = merged(top_users(snap, self.hogs))
        for i, r in enumerate(self.top_rows):
            if i < len(tops):
                r.show_top(tops[i])
                r.show()
            else:
                r.hide()
        sugg = snap.suggestions
        self.ram_percent = snap.ram_percent
        self.ram_of = {g.key: g.stoppable_ram for g in sugg}
        wanted = {g.key: g for g in sugg}
        for k in list(self.rows):
            if k not in wanted:
                self.rows.pop(k).deleteLater()
        for i, g in enumerate(sugg):
            r = self.rows.get(g.key)
            if r is None:
                r = self.rows[g.key] = SuggestionRow(g)
                r.end.connect(lambda key: self.stop_requested.emit([key]))
                r.keep.connect(lambda key: self.keep_requested.emit(key, True))
                r.details.connect(self.details_requested.emit)
                r.toggled.connect(self._update_header)
            else:
                r.refresh(g)
            if self.list_l.indexOf(r) != i:
                self.list_l.insertWidget(i, r)
        self.empty.setVisible(not sugg)
        self._update_header()

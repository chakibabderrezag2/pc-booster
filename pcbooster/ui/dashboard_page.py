"""Dashboard: what can be stopped right now, with reasons, and one-click actions."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ..core.suggest import fmt_bytes
from . import theme
from .widgets import card, chip, muted, title


class SuggestionCard(QFrame):
    stop = Signal(str)
    keep = Signal(str)

    def __init__(self, g):
        super().__init__()
        self.setObjectName("card")
        self.key = g.key
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(14)
        self.icon = QLabel()
        self.icon.setFixedSize(QSize(36, 36))
        self.icon.setPixmap(theme.icons().get(g.exe).pixmap(32, 32))
        lay.addWidget(self.icon, 0, Qt.AlignTop)

        mid = QVBoxLayout()
        mid.setSpacing(6)
        self.name = QLabel()
        self.name.setStyleSheet("font-size: 11.5pt; font-weight: 700;")
        mid.addWidget(self.name)
        self.chips_box = QWidget()
        self.chips = QGridLayout(self.chips_box)
        self.chips.setContentsMargins(0, 0, 0, 0)
        self.chips.setHorizontalSpacing(6)
        self.chips.setVerticalSpacing(6)
        mid.addWidget(self.chips_box)
        lay.addLayout(mid, 1)

        right = QVBoxLayout()
        right.setSpacing(6)
        self.ram = QLabel()
        self.ram.setAlignment(Qt.AlignRight)
        self.ram.setStyleSheet(f"font-size: 14pt; font-weight: 700; color: {theme.ACCENT};")
        right.addWidget(self.ram)
        sub = muted("RAM freed", wrap=False)
        sub.setAlignment(Qt.AlignRight)
        right.addWidget(sub)
        btns = QHBoxLayout()
        kb = QPushButton("Keep")
        kb.setObjectName("ghost")
        kb.setToolTip("Never suggest this program again")
        sb = QPushButton("Stop")
        sb.setObjectName("danger")
        btns.addWidget(kb)
        btns.addWidget(sb)
        right.addLayout(btns)
        lay.addLayout(right)
        kb.clicked.connect(lambda: self.keep.emit(self.key))
        sb.clicked.connect(lambda: self.stop.emit(self.key))
        self._reasons: list[str] = []
        self.refresh(g)

    def refresh(self, g):
        extra = f"  ·  {g.count} processes" if g.count > 1 else ""
        self.name.setText(f"{g.display}<span style='color:{theme.MUTED}; font-weight:400; font-size:9pt'>"
                          f"  {g.name}{extra}</span>")
        self.ram.setText(fmt_bytes(g.stoppable_ram))
        if g.reasons != self._reasons:
            self._reasons = list(g.reasons)
            while self.chips.count():
                w = self.chips.takeAt(0).widget()
                if w:
                    w.deleteLater()
            for i, r in enumerate(g.reasons):
                self.chips.addWidget(chip(r), i // 2, i % 2, Qt.AlignLeft)


class DashboardPage(QWidget):
    stop_requested = Signal(list)
    keep_requested = Signal(str, bool)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(14)

        hero = card()
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(20, 16, 20, 16)
        txt = QVBoxLayout()
        self.headline = QLabel("Scanning your PC…")
        self.headline.setObjectName("bigNumber")
        self.subline = muted("PC Booster looks for programs that use RAM, CPU or GPU while you are not using them.")
        txt.addWidget(self.headline)
        txt.addWidget(self.subline)
        hl.addLayout(txt, 1)
        self.stop_all = QPushButton("⚡  Stop all suggested")
        self.stop_all.setObjectName("primary")
        self.stop_all.setEnabled(False)
        hl.addWidget(self.stop_all, 0, Qt.AlignVCenter)
        lay.addWidget(hero)

        row = QHBoxLayout()
        row.addWidget(title("Can be stopped"))
        row.addStretch()
        self.hint = muted("Nothing is stopped until you click. Windows and security programs are always protected.",
                          wrap=False)
        row.addWidget(self.hint)
        lay.addLayout(row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_w = QWidget()
        self.list_w.setObjectName("transparent")
        self.scroll.viewport().setObjectName("transparent")
        self.list_l = QVBoxLayout(self.list_w)
        self.list_l.setContentsMargins(0, 0, 6, 0)
        self.list_l.setSpacing(10)
        self.empty = QLabel("✓  Your PC looks good. Nothing needs to be stopped right now.")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet(f"color: {theme.GREEN}; font-size: 12pt; padding: 40px;")
        self.empty.hide()
        self.list_l.addWidget(self.empty)
        self.list_l.addStretch()
        self.scroll.setWidget(self.list_w)
        lay.addWidget(self.scroll, 1)

        self.cards: dict[str, SuggestionCard] = {}
        self.keys: list[str] = []
        self.stop_all.clicked.connect(lambda: self.stop_requested.emit(list(self.keys)))

    def update_snapshot(self, snap):
        sugg = snap.suggestions
        self.keys = [g.key for g in sugg]
        total = sum(g.stoppable_ram for g in sugg)
        if sugg:
            self.headline.setText(f"Free up ~{fmt_bytes(total)} of RAM")
            self.subline.setText(f"{len(sugg)} program{'s' if len(sugg) != 1 else ''} running that you don't seem "
                                 f"to be using. Your RAM is at {snap.ram_percent:.0f}%.")
        else:
            self.headline.setText("All clear")
            self.subline.setText(f"RAM is at {snap.ram_percent:.0f}%. No background program is worth stopping now.")
        self.stop_all.setEnabled(bool(sugg))
        self.empty.setVisible(not sugg)

        wanted = {g.key: g for g in sugg}
        for k in list(self.cards):
            if k not in wanted:
                self.cards.pop(k).deleteLater()
        for i, g in enumerate(sugg):
            c = self.cards.get(g.key)
            if c is None:
                c = self.cards[g.key] = SuggestionCard(g)
                c.stop.connect(lambda key: self.stop_requested.emit([key]))
                c.keep.connect(lambda key: self.keep_requested.emit(key, True))
            else:
                c.refresh(g)
            # keep order: cards first (index i), then the empty label and the stretch
            if self.list_l.indexOf(c) != i:
                self.list_l.insertWidget(i, c)

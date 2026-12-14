"""Dark gamer theme: colors, stylesheet, app icon, and the program-icon cache."""
from __future__ import annotations

from PySide6.QtCore import QFileInfo, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFileIconProvider

BG = "#0f1117"
PANEL = "#141720"
CARD = "#181b24"
CARD_HI = "#1f2330"
BORDER = "#262a36"
TEXT = "#e6e8ef"
MUTED = "#8b90a0"
ACCENT = "#22d3ee"
VIOLET = "#8b5cf6"
GREEN = "#22c55e"
AMBER = "#f59e0b"
RED = "#ef4444"


def level_color(pct: float) -> str:
    return GREEN if pct < 60 else AMBER if pct < 85 else RED


QSS = f"""
* {{ font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#root {{ background: {BG}; }}
QWidget#sidebar {{ background: {PANEL}; border-right: 1px solid {BORDER}; }}
QWidget#header {{ background: {PANEL}; border-bottom: 1px solid {BORDER}; }}
QLabel#appTitle {{ font-size: 15pt; font-weight: 700; color: {TEXT}; }}
QLabel#appSub {{ color: {MUTED}; font-size: 9pt; }}
QLabel#pageTitle {{ font-size: 16pt; font-weight: 700; }}
QLabel#muted, QLabel[muted="true"] {{ color: {MUTED}; }}
QLabel#bigNumber {{ font-size: 20pt; font-weight: 700; color: {ACCENT}; }}
QPushButton#nav {{
    text-align: left; padding: 10px 14px; border: none; border-radius: 8px; background: transparent;
    color: {MUTED}; font-size: 10.5pt; font-weight: 600;
}}
QPushButton#nav:hover {{ background: {CARD}; color: {TEXT}; }}
QPushButton#nav:checked {{ background: {CARD_HI}; color: {ACCENT}; border-left: 3px solid {ACCENT}; }}
QPushButton {{
    background: {CARD_HI}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px; font-weight: 600;
}}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #555a68; border-color: {BORDER}; }}
QPushButton#primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {VIOLET});
    color: #05070c; border: none; padding: 9px 18px;
}}
QPushButton#primary:hover {{ background: {ACCENT}; }}
QPushButton#primary:disabled {{ background: {CARD_HI}; color: #555a68; }}
QPushButton#danger {{ background: transparent; border: 1px solid {RED}; color: #fca5a5; }}
QPushButton#danger:hover {{ background: {RED}; color: white; }}
QPushButton#ghost {{ background: transparent; border: 1px solid {BORDER}; color: {MUTED}; }}
QPushButton#ghost:hover {{ color: {TEXT}; border-color: {MUTED}; }}
QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#card:hover {{ border-color: #33384a; }}
QLabel#chip {{
    background: #1c2030; border: 1px solid {BORDER}; border-radius: 9px; padding: 2px 8px; color: #c7cbe0; font-size: 9pt;
}}
QLabel#banner {{ background: #2a2111; border: 1px solid #5c4513; border-radius: 8px; padding: 8px 12px; color: #fcd34d; }}
QLineEdit, QSpinBox, QComboBox {{
    min-height: 22px;
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 10px; selection-background-color: {VIOLET};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER}; selection-background-color: {CARD_HI}; }}
QTableView, QTableWidget, QListWidget {{
    background: {CARD}; alternate-background-color: #1a1d27; border: 1px solid {BORDER}; border-radius: 10px;
    gridline-color: transparent; selection-background-color: #26304a; selection-color: {TEXT}; outline: none;
}}
QTableView::item, QTableWidget::item {{ padding: 4px 6px; border: none; }}
QListWidget::item {{ padding: 7px 10px; border-radius: 6px; }}
QListWidget::item:selected {{ background: #26304a; color: {ACCENT}; }}
QHeaderView::section {{
    background: {PANEL}; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER}; padding: 7px 6px; font-weight: 600;
}}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2c3142; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #3a4057; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QWidget#transparent {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2c3142; border-radius: 4px; min-width: 30px; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 34px; height: 18px; border-radius: 9px; background: #2c3142; border: 1px solid {BORDER}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QCheckBox::indicator:disabled {{ background: #1d202a; }}
QCheckBox::indicator:checked:disabled {{ background: #1b5563; border-color: #1b5563; }}
QMenu {{ background: {CARD}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 22px; border-radius: 6px; }}
QMenu::item:selected {{ background: {CARD_HI}; color: {ACCENT}; }}
QMenu::item:disabled {{ color: #555a68; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
QToolTip {{ background: {CARD_HI}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; }}
QDialog {{ background: {BG}; }}
QMessageBox {{ background: {BG}; }}
"""


def app_icon(size: int = 64) -> QIcon:
    """A cyan-violet lightning bolt in a rounded square."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(2, 2, size - 4, size - 4)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(CARD_HI))
    p.drawRoundedRect(r, size * 0.22, size * 0.22)
    g = QLinearGradient(QPointF(0, 0), QPointF(size, size))
    g.setColorAt(0, QColor(ACCENT))
    g.setColorAt(1, QColor(VIOLET))
    s = size / 64
    path = QPainterPath()
    pts = [(36, 8), (16, 36), (30, 36), (26, 56), (48, 26), (34, 26), (38, 8)]
    path.moveTo(pts[0][0] * s, pts[0][1] * s)
    for x, y in pts[1:]:
        path.lineTo(x * s, y * s)
    path.closeSubpath()
    p.setBrush(g)
    p.drawPath(path)
    p.end()
    return QIcon(pm)


class IconCache:
    def __init__(self):
        self._prov = QFileIconProvider()
        self._cache: dict[str, QIcon] = {}
        self._default = self._prov.icon(QFileIconProvider.File)

    def get(self, path: str) -> QIcon:
        if not path:
            return self._default
        ic = self._cache.get(path)
        if ic is None:
            ic = self._prov.icon(QFileInfo(path))
            if ic.isNull():
                ic = self._default
            self._cache[path] = ic
        return ic


ICONS: IconCache | None = None


def icons() -> IconCache:
    global ICONS
    if ICONS is None:
        ICONS = IconCache()
    return ICONS

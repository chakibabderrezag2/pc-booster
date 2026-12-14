"""Windows 11 (Fluent) dark theme: system accent color, Segoe Fluent Icons, stylesheet, icon caches."""
from __future__ import annotations

import ctypes
import winreg

from PySide6.QtCore import QFileInfo, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFileIconProvider


def _system_accent() -> str:
    """The user's Windows accent color, lightened for dark mode like Windows does; fallback Win11 blue."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent") as k:
            data, _ = winreg.QueryValueEx(k, "AccentPalette")
            # palette = 8 RGBA colors from light to dark; index 1 is "Light 2", used for dark-theme accents
            r, g, b = data[4], data[5], data[6]
            return f"#{r:02x}{g:02x}{b:02x}"
    except OSError:
        return "#60cdff"


ACCENT = _system_accent()
BG = "#202020"            # window (Mica-like)
SURFACE = "#2b2b2b"       # cards
SURFACE_HI = "#323232"    # hover
SURFACE_LO = "#1c1c1c"
STROKE = "#3a3a3a"
STROKE_SOFT = "#2f2f2f"
TEXT = "#ffffff"
TEXT2 = "#c5c5c5"
TEXT3 = "#9a9a9a"
GREEN = "#6ccb5f"
AMBER = "#fce100"
RED = "#ff99a4"
RED_SOLID = "#c42b1c"
# graph colors, as in Task Manager
CPU_COLOR = ACCENT
RAM_COLOR = "#b38cff"
GPU_COLOR = "#6ccb5f"


def _on_accent() -> str:
    c = QColor(ACCENT)
    return "#000000" if (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) > 140 else "#ffffff"


ON_ACCENT = _on_accent()


def mix(c1: str, c2: str, t: float) -> str:
    """Blend two colors: t=0 gives c1, t=1 gives c2."""
    a, b = QColor(c1), QColor(c2)
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t)).name()


ACCENT_LIGHT = QColor(ACCENT).lighter(118).name()
HERO_TOP = mix(SURFACE, ACCENT, 0.16)     # accent-tinted card for the Home hero
HERO_BOTTOM = mix(SURFACE, "#000000", 0.08)


def level_color(pct: float) -> str:
    return GREEN if pct < 70 else AMBER if pct < 88 else RED


QSS = f"""
* {{ font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#root, QDialog, QMessageBox {{ background: {BG}; }}
QWidget#sidebar, QWidget#header {{ background: {BG}; }}
QWidget#content {{ background: {SURFACE_LO}; border-top-left-radius: 8px; border-left: 1px solid {STROKE_SOFT};
                   border-top: 1px solid {STROKE_SOFT}; }}
QWidget#transparent, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QLabel#appTitle {{ font-size: 10pt; color: {TEXT2}; }}
QLabel#pageTitle {{ font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 20pt; font-weight: 600; }}
QLabel#sectionTitle {{ font-size: 11pt; font-weight: 600; }}
QLabel[muted="true"] {{ color: {TEXT3}; }}
QLabel[secondary="true"] {{ color: {TEXT2}; }}
QPushButton#nav {{
    text-align: left; padding: 8px 12px; border: none; border-radius: 5px; background: transparent; color: {TEXT};
}}
QPushButton#nav:hover {{ background: #2d2d2d; }}
QPushButton#nav:checked {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {mix("#2d2d2d", ACCENT, 0.14)},
    stop:1 #2d2d2d); font-weight: 600; }}
QPushButton {{
    background: #2d2d2d; border: 1px solid #353535; border-bottom-color: #2a2a2a; border-radius: 5px;
    padding: 6px 14px; min-height: 20px;
}}
QPushButton:hover {{ background: #323232; }}
QPushButton:pressed {{ background: #272727; color: {TEXT2}; }}
QPushButton:disabled {{ color: #5d5d5d; background: #262626; border-color: #2c2c2c; }}
QPushButton#accent {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {ACCENT_LIGHT}, stop:1 {ACCENT});
    color: {ON_ACCENT}; border: 1px solid {QColor(ACCENT).darker(115).name()}; font-weight: 600; }}
QPushButton#accent:hover {{ background: {QColor(ACCENT).darker(110).name()}; }}
QPushButton#accent:pressed {{ background: {QColor(ACCENT).darker(125).name()}; }}
QPushButton#accent:disabled {{ background: #3a3a3a; color: #7a7a7a; border-color: #3a3a3a; }}
QPushButton#subtle {{ background: transparent; border: 1px solid transparent; color: {TEXT2}; }}
QPushButton#subtle:hover {{ background: #2d2d2d; color: {TEXT}; }}
QPushButton#link {{ background: transparent; border: none; color: {ACCENT}; padding: 4px 6px; }}
QPushButton#link:hover {{ text-decoration: underline; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {STROKE_SOFT}; border-radius: 7px; }}
QFrame#hero {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {HERO_TOP}, stop:1 {HERO_BOTTOM});
    border: 1px solid {mix(STROKE_SOFT, ACCENT, 0.25)}; border-radius: 9px; }}
QFrame#row {{ background: {SURFACE}; border: 1px solid {STROKE_SOFT}; border-radius: 5px; }}
QFrame#row:hover {{ background: {SURFACE_HI}; }}
QFrame#row[selected="true"] {{ border-color: {ACCENT}; }}
QFrame#infobar {{ border-radius: 5px; border: 1px solid {STROKE}; }}
QLineEdit, QSpinBox, QComboBox {{
    background: #2d2d2d; border: 1px solid #353535; border-bottom: 1px solid #8a8a8a; border-radius: 5px;
    padding: 5px 10px; min-height: 20px; selection-background-color: {ACCENT}; selection-color: {ON_ACCENT};
}}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ background: #1f1f1f; border-bottom: 2px solid {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{ background: #2c2c2c; border: 1px solid {STROKE}; selection-background-color: #383838;
                               outline: none; padding: 4px; }}
QTableView, QTableWidget, QListWidget {{
    background: {SURFACE}; alternate-background-color: #2e2e2e; border: 1px solid {STROKE_SOFT}; border-radius: 7px;
    gridline-color: transparent; selection-background-color: #3a3a3a; selection-color: {TEXT}; outline: none;
}}
QTableView::item, QTableWidget::item {{ padding: 2px 8px; border: none; }}
QTableView::item:hover, QTableWidget::item:hover {{ background: #333333; }}
QTableView::item:selected, QTableWidget::item:selected {{ background: #3a3a3a; }}
QListWidget::item {{ padding: 8px 10px; border-radius: 4px; margin: 1px 2px; }}
QListWidget::item:hover {{ background: #333333; }}
QListWidget::item:selected {{ background: #383838; color: {TEXT}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: {SURFACE}; color: {TEXT2}; border: none; border-bottom: 1px solid {STROKE_SOFT};
    border-right: 1px solid {STROKE_SOFT}; padding: 6px 8px; font-size: 9pt;
}}
QHeaderView::section:hover {{ background: #323232; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 4px 1px; }}
QScrollBar::handle:vertical {{ background: #5a5a5a; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #8a8a8a; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 1px 4px; }}
QScrollBar::handle:horizontal {{ background: #5a5a5a; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator {{ width: 38px; height: 18px; border-radius: 10px; border: 1px solid #9a9a9a; background: #272727; }}
QCheckBox::indicator:hover {{ background: #303030; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QCheckBox::indicator:disabled {{ border-color: #4a4a4a; background: #262626; }}
QCheckBox::indicator:checked:disabled {{ background: #4a4a4a; border-color: #4a4a4a; }}
QCheckBox#select::indicator {{ width: 16px; height: 16px; border-radius: 4px; }}
QMenu {{ background: #2c2c2c; border: 1px solid {STROKE}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 7px 28px 7px 12px; border-radius: 4px; margin: 1px 2px; }}
QMenu::item:selected {{ background: #383838; }}
QMenu::item:disabled {{ color: #6d6d6d; }}
QMenu::separator {{ height: 1px; background: {STROKE}; margin: 4px 6px; }}
QStatusBar {{ background: {BG}; color: {TEXT3}; font-size: 9pt; }}
QStatusBar::item {{ border: none; }}
QToolTip {{ background: #2c2c2c; color: {TEXT}; border: 1px solid {STROKE}; padding: 5px 8px; border-radius: 4px; }}
"""


# ---------------------------------------------------------------- icons
_ICON_FAMILY: str | None = None


def icon_font_family() -> str:
    global _ICON_FAMILY
    if _ICON_FAMILY is None:
        fams = set(QFontDatabase.families())
        _ICON_FAMILY = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fams), "Segoe UI Symbol")
    return _ICON_FAMILY


class G:
    """Segoe Fluent Icons code points."""
    HOME = ""
    APPS = ""
    POWER = ""
    ROCKET = ""   # lightning bolt
    SETTINGS = ""
    STOP = ""
    PIN = ""
    FOLDER = ""
    INFO = ""
    CHECK = ""
    WARNING = ""
    ADD = ""
    DELETE = ""
    RENAME = ""
    REFRESH = ""
    SHIELD = ""
    LOCK = ""
    SEARCH = ""
    CLOSE = ""
    GAME = ""
    VIDEO = ""
    CODE = ""
    BROADCAST = ""
    BOOK = ""
    BATTERY = ""
    STAR = ""


def glyph_icon(ch: str, color: str = TEXT, size: int = 16) -> QIcon:
    pm = QPixmap(size * 2, size * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.TextAntialiasing)
    f = QFont(icon_font_family())
    f.setPixelSize(size)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, ch)
    p.end()
    return QIcon(pm)


def glyph_font(px: int = 16) -> QFont:
    f = QFont(icon_font_family())
    f.setPixelSize(px)
    return f


def app_icon(size: int = 64) -> QIcon:
    """Flat accent tile with a white bolt, like a Windows 11 app icon."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0f6cbd"))
    p.drawRoundedRect(QRectF(2, 2, size - 4, size - 4), size * 0.2, size * 0.2)
    s = size / 64
    path = QPainterPath()
    pts = [(36, 10), (18, 36), (30, 36), (27, 54), (46, 27), (34, 27), (38, 10)]
    path.moveTo(pts[0][0] * s, pts[0][1] * s)
    for x, y in pts[1:]:
        path.lineTo(QPointF(x * s, y * s))
    path.closeSubpath()
    p.setBrush(QColor("#ffffff"))
    p.drawPath(path)
    p.end()
    return QIcon(pm)


class IconCache:
    def __init__(self):
        self._prov = QFileIconProvider()
        self._cache: dict[str, QIcon] = {}
        self._default = glyph_icon("", TEXT3, 16)  # generic app window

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


# ---------------------------------------------------------------- native window chrome
def apply_dark_titlebar(win_id: int) -> None:
    """Dark title bar + Mica backdrop on Windows 11 (silently ignored on older Windows)."""
    try:
        dwm = ctypes.windll.dwmapi
        hwnd = ctypes.c_void_p(int(win_id))
        on = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), ctypes.sizeof(on))   # immersive dark mode
        caption = ctypes.c_int(0x00202020)                                        # COLORREF 0x00BBGGRR
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    except Exception:  # nosec B110 - cosmetic only, older Windows lacks these attributes
        pass


# ---------------------------------------------------------------- Windows 11 toggle switches
def _toggle_png(path: str, on: bool, enabled: bool, rtl: bool = False) -> None:
    w, h = 40, 20
    pm = QPixmap(w * 2, h * 2)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(0.5, 0.5, w - 1, h - 1)
    if on:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACCENT if enabled else "#5a5a5a"))
        p.drawRoundedRect(r, h / 2, h / 2)
        p.setBrush(QColor(ON_ACCENT if enabled else "#2b2b2b"))
        p.drawEllipse(QPointF(h / 2 if rtl else w - h / 2, h / 2), 6, 6)
    else:
        p.setPen(QColor("#9a9a9a" if enabled else "#4a4a4a"))
        p.setBrush(QColor("#272727"))
        p.drawRoundedRect(r, h / 2, h / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#cfcfcf" if enabled else "#4a4a4a"))
        p.drawEllipse(QPointF(w - h / 2 if rtl else h / 2, h / 2), 5, 5)
    p.end()
    pm.save(path, "PNG")


def _check_png(path: str) -> None:
    pm = QPixmap(32, 32)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawRoundedRect(QRectF(0.5, 0.5, 15, 15), 4, 4)
    pen = QPen(QColor(ON_ACCENT), 1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.drawPolyline([QPointF(4.2, 8.3), QPointF(6.8, 10.8), QPointF(11.8, 5.2)])
    p.end()
    pm.save(path, "PNG")


def stylesheet() -> str:
    """Full stylesheet. Call after QApplication exists (it renders the switch images)."""
    import os
    import tempfile
    d = os.path.join(tempfile.gettempdir(), "pcbooster-ui")
    os.makedirs(d, exist_ok=True)
    from .. import i18n
    rtl = i18n.is_rtl()
    files = {}
    for on in (True, False):
        for en in (True, False):
            f = os.path.join(d, f"toggle_{int(on)}{int(en)}{int(rtl)}.png").replace("\\", "/")
            _toggle_png(f, on, en, rtl)
            files[(on, en)] = f
    check = os.path.join(d, "check.png").replace("\\", "/")
    _check_png(check)
    return QSS + f"""
QCheckBox::indicator {{ width: 40px; height: 20px; border: none; background: transparent; }}
QCheckBox::indicator:unchecked {{ image: url({files[(False, True)]}); }}
QCheckBox::indicator:checked {{ image: url({files[(True, True)]}); }}
QCheckBox::indicator:unchecked:disabled {{ image: url({files[(False, False)]}); }}
QCheckBox::indicator:checked:disabled {{ image: url({files[(True, False)]}); }}
QCheckBox#select::indicator {{ width: 16px; height: 16px; border-radius: 4px; image: none;
    border: 1px solid #9a9a9a; background: #272727; }}
QCheckBox#select::indicator:checked {{ image: url({check}); background: transparent; border: none; }}
"""

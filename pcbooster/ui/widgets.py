"""Reusable widgets: live metric tiles with history graphs, in-app info bar, background-task runner, helpers."""
from __future__ import annotations

from ..i18n import tr

import threading
from collections import deque
from typing import Callable

from PySide6.QtCore import (QEasingCurve, QObject, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer,
                            QVariantAnimation, Signal, Slot)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QFontMetrics, QLinearGradient, QPainter,
                           QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QWidget)

from . import theme


class MetricTile(QFrame):
    """Task-Manager-style tile: name, animated value, sub-line, and a 60-sample history graph. Clickable."""
    clicked = Signal()

    def __init__(self, name: str, color: str, parent=None):
        super().__init__(parent)
        self.name, self.color = name, QColor(color)
        self.history: deque[float] = deque([0.0] * 60, maxlen=60)
        self.shown = 0.0
        self.target = 0.0
        self.sub = ""
        self.na = False
        self.hover = False
        self._started = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(QSize(210, 96))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.anim = QVariantAnimation(self, duration=450, easingCurve=QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._tick)

    def sizeHint(self):
        return QSize(240, 96)

    def _tick(self, v):
        self.shown = float(v)
        self.update()

    def set(self, value: float, sub: str = "", na: bool = False):
        self.na, self.sub = na, sub
        value = max(0.0, min(100.0, value))
        if not self._started:
            self._started = True
            self.history.extend([value] * self.history.maxlen)  # start the graph at the real level
            self.shown = value
        self.history.append(value)
        self.anim.stop()
        self.anim.setStartValue(self.shown)
        self.anim.setEndValue(value)
        self.anim.start()
        self.setToolTip(f"{self.name}: {tr('not available') if na else f'{value:.0f}%'}\n{sub}\n"
                        + tr("Click to sort programs by {name}", name=self.name))

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -4.5)
        if self.hover:  # lift: the card rises 2 px and casts a soft shadow
            for i, a in enumerate((40, 24, 12)):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, a))
                p.drawRoundedRect(r.adjusted(1 + i, 3 + i, -1 - i, 3 + i), 8, 8)
            r = r.translated(0, -2) if r.top() >= 2 else r
        p.setPen(QPen(QColor(theme.STROKE if self.hover else theme.STROKE_SOFT), 1))
        p.setBrush(QColor(theme.SURFACE_HI if self.hover else theme.SURFACE))
        p.drawRoundedRect(r, 7, 7)

        # graph in the lower part
        g = QRectF(r.left() + 1, r.top() + 44, r.width() - 2, r.height() - 45)
        pts = list(self.history)
        if not self.na and len(pts) > 1:
            step = g.width() / (len(pts) - 1)
            path = QPainterPath(QPointF(g.left(), g.bottom()))
            for i, v in enumerate(pts):
                path.lineTo(QPointF(g.left() + i * step, g.bottom() - v / 100 * g.height()))
            line = QPainterPath(path)
            path.lineTo(QPointF(g.right(), g.bottom()))
            path.closeSubpath()
            grad = QLinearGradient(g.topLeft(), g.bottomLeft())
            c1 = QColor(self.color)
            c1.setAlpha(70)
            c2 = QColor(self.color)
            c2.setAlpha(8)
            grad.setColorAt(0, c1)
            grad.setColorAt(1, c2)
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(r, 7, 7)
            p.setClipPath(clip)
            p.fillPath(path, grad)
            p.setPen(QPen(self.color, 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawPath(line)
            p.restore()

        # Text: name and value on the leading side, detail on the trailing side (mirrored for right-to-left).
        rtl = self.layoutDirection() == Qt.RightToLeft
        lead = (Qt.AlignRight if rtl else Qt.AlignLeft) | Qt.AlignVCenter | Qt.AlignAbsolute
        trail = (Qt.AlignLeft if rtl else Qt.AlignRight) | Qt.AlignVCenter | Qt.AlignAbsolute
        half = (r.width() - 28) / 2
        name_r = QRectF(r.right() - 14 - half if rtl else r.left() + 14, r.top() + 10, half, 18)
        sub_r = QRectF(r.left() + 14 if rtl else r.left() + 14 + half, r.top() + 10, half, 18)
        f = QFont("Segoe UI Variable Text")
        f.setPixelSize(13)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT2))
        p.drawText(name_r, lead, QFontMetrics(f).elidedText(self.name, Qt.ElideRight, int(half)))
        f2 = QFont("Segoe UI Variable Display")
        f2.setPixelSize(22)
        f2.setWeight(QFont.DemiBold)
        p.setFont(f2)
        p.setPen(QColor(theme.TEXT))
        txt = "—" if self.na else f"{self.shown:.0f}%"
        p.drawText(QRectF(r.left() + 14, r.top() + 24, r.width() - 28, 26), lead, txt)
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT3))
        p.drawText(sub_r, trail, QFontMetrics(f).elidedText(self.sub, Qt.ElideRight, int(half)))
        p.end()


class InfoBar(QFrame):
    """Windows-style inline notification (success / warning / error / info) that hides itself."""
    KINDS = {
        "success": (theme.G.CHECK, "#393d1b", "#6ccb5f"),
        "warning": (theme.G.WARNING, "#433519", "#fce100"),
        "error": (theme.G.WARNING, "#442726", "#ff99a4"),
        "info": (theme.G.INFO, "#2b2b2b", theme.ACCENT),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("infobar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 8, 8)
        lay.setSpacing(12)
        self.icon = QLabel()
        self.icon.setFont(theme.glyph_font(16))
        self.text = QLabel()
        self.text.setWordWrap(True)
        close = QPushButton(theme.G.CLOSE)
        close.setObjectName("subtle")
        close.setFont(theme.glyph_font(10))
        close.setFixedSize(28, 28)
        close.clicked.connect(self.hide_bar)
        lay.addWidget(self.icon)
        lay.addWidget(self.text, 1)
        lay.addWidget(close)
        self.timer = QTimer(self, singleShot=True, timeout=self.hide_bar)
        self.fx = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.fx)
        self.fade = QPropertyAnimation(self.fx, b"opacity", self, duration=220)
        self.hide()

    def show_message(self, text: str, kind: str = "success", seconds: int = 7):
        glyph, bg, fg = self.KINDS.get(kind, self.KINDS["info"])
        self.setStyleSheet(f"QFrame#infobar {{ background: {bg}; }}")
        self.icon.setText(glyph)
        self.icon.setStyleSheet(f"color: {fg};")
        self.text.setText(text)
        self.fade.stop()
        self.fx.setOpacity(0.0)
        self.show()
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.start()
        self.timer.start(seconds * 1000)

    def hide_bar(self):
        self.timer.stop()
        self.hide()


class _Bridge(QObject):
    done = Signal(object, object)

    @Slot(object, object)
    def _call(self, cb, result):
        cb(result)


_bridge: _Bridge | None = None


def run_in_background(fn: Callable[[], object], on_done: Callable[[object], None]) -> None:
    """Run fn in a thread, then call on_done(result) on the UI thread. Exceptions are passed as the result."""
    global _bridge
    if _bridge is None:
        _bridge = _Bridge()
        _bridge.done.connect(_bridge._call, Qt.QueuedConnection)

    def work():
        try:
            res = fn()
        except Exception as ex:  # noqa: BLE001
            res = ex
        _bridge.done.emit(on_done, res)

    threading.Thread(target=work, daemon=True).start()


def card() -> QFrame:
    f = QFrame()
    f.setObjectName("card")
    return f


def muted(text: str = "", wrap: bool = True) -> QLabel:
    lb = QLabel(text)
    lb.setProperty("muted", True)
    lb.setWordWrap(wrap)
    return lb


def secondary(text: str = "", wrap: bool = True) -> QLabel:
    lb = QLabel(text)
    lb.setProperty("secondary", True)
    lb.setWordWrap(wrap)
    return lb


def title(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("pageTitle")
    return lb


def section(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("sectionTitle")
    return lb


def glyph_label(ch: str, px: int = 16, color: str | None = None) -> QLabel:
    # Drawn as a picture: a style sheet on the label would replace the icon font with the text font.
    lb = QLabel()
    lb.setPixmap(theme.glyph_icon(ch, color or theme.TEXT, px).pixmap(px, px))
    lb.setFixedWidth(px + 8)
    lb.setAlignment(Qt.AlignCenter)
    return lb


def icon_button(ch: str, text: str = "", kind: str = "") -> QPushButton:
    """Button with a Fluent glyph (and optional text)."""
    b = QPushButton(f"  {text}" if text else "")
    b.setIcon(theme.glyph_icon(ch, theme.ON_ACCENT if kind == "accent" else theme.TEXT, 14))
    if kind:
        b.setObjectName(kind)
    return b


def animations_enabled() -> bool:
    """Follow Windows: Settings > Accessibility > Visual effects > Animation effects."""
    try:
        import ctypes
        v = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(v), 0)  # SPI_GETCLIENTAREAANIMATION
        return bool(v.value)
    except (AttributeError, OSError):
        return True


class RingGauge(QWidget):
    """A shaded, 3D-looking ring that shows a percentage. Painted with QPainter (no 3D engine, no GPU load).
    It only animates when the value changes."""

    def __init__(self, label: str = "", size: int = 104):
        super().__init__()
        self.label = label
        self.value = 0.0
        self.shown = 0.0
        self.setFixedSize(size, size)
        self.anim = QVariantAnimation(self, duration=600, easingCurve=QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(lambda v: (setattr(self, "shown", float(v)), self.update()))

    def set(self, value: float):
        value = max(0.0, min(100.0, value))
        if abs(value - self.value) < 1.0 and self.shown:
            return
        self.value = value
        if animations_enabled() and self.isVisible():
            self.anim.stop()
            self.anim.setStartValue(self.shown)
            self.anim.setEndValue(value)
            self.anim.start()
        else:
            self.shown = value
            self.update()

    @staticmethod
    def level_color(v: float) -> QColor:
        return QColor("#6ccb5f" if v < 70 else "#fce100" if v < 85 else "#ff99a4")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width()
        thick = s * 0.13
        r = QRectF(thick / 2 + 3, thick / 2 + 1, s - thick - 6, s - thick - 6)
        center = r.center()
        # soft shadow under the ring (gives depth)
        sh = QRadialGradient(QPointF(center.x(), center.y() + s * 0.06), s * 0.52)
        sh.setColorAt(0.75, QColor(0, 0, 0, 90))
        sh.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(sh)
        p.drawEllipse(QPointF(center.x(), center.y() + s * 0.06), s * 0.52, s * 0.52)
        # recessed track: darker at the top, lighter at the bottom
        track = QLinearGradient(r.topLeft(), r.bottomLeft())
        track.setColorAt(0, QColor("#151515"))
        track.setColorAt(1, QColor("#3a3a3a"))
        pen = QPen(QBrush(track), thick)
        pen.setCapStyle(Qt.FlatCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(r)
        # value arc: a shaded tube (light edge -> color -> dark edge) going clockwise from the top
        base = self.level_color(self.shown)
        cone = QConicalGradient(center, 90)
        cone.setColorAt(0.0, base.lighter(135))
        cone.setColorAt(0.5, base)
        cone.setColorAt(1.0, base.darker(130))
        pen = QPen(QBrush(cone), thick)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        span = -self.shown / 100 * 360 * 16
        if self.layoutDirection() == Qt.RightToLeft:
            span = -span
        p.drawArc(r, 90 * 16, int(span))
        # glossy highlight on the upper half of the tube
        gloss = QPen(QColor(255, 255, 255, 60), thick * 0.28)
        gloss.setCapStyle(Qt.RoundCap)
        p.setPen(gloss)
        g = r.adjusted(-thick * 0.22, -thick * 0.22, thick * 0.22, thick * 0.22)
        p.drawArc(g, 150 * 16, -120 * 16)
        # text
        f = QFont("Segoe UI Variable Display")
        f.setPixelSize(int(s * 0.22))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(0, s * 0.27, s, s * 0.3), Qt.AlignCenter, f"{self.shown:.0f}%")
        f.setPixelSize(int(s * 0.11))
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT2))
        p.drawText(QRectF(0, s * 0.56, s, s * 0.16), Qt.AlignCenter, self.label)

"""Reusable widgets: circular gauge, background-task runner, small helpers."""
from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QObject, QRectF, QSize, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QWidget

from . import theme


class Gauge(QWidget):
    """Circular percentage gauge with a label and a sub-line (e.g. '9.8 / 16 GB')."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.label = label
        self.value = 0.0
        self.sub = ""
        self.na = False
        self.setMinimumSize(QSize(118, 118))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def sizeHint(self):
        return QSize(118, 118)

    def set(self, value: float, sub: str = "", na: bool = False):
        self.value, self.sub, self.na = max(0.0, min(100.0, value)), sub, na
        self.setToolTip(f"{self.label}: {'n/a' if na else f'{value:.0f}%'}  {sub}")
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height()) - 14
        r = QRectF((self.width() - side) / 2, 7, side, side)
        pen = QPen(QColor(theme.BORDER), 9, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(r, 225 * 16, -270 * 16)
        if not self.na:
            pen.setColor(QColor(theme.level_color(self.value)))
            p.setPen(pen)
            p.drawArc(r, 225 * 16, int(-270 * 16 * self.value / 100))
        p.setPen(QColor(theme.TEXT))
        f = QFont("Segoe UI Variable Display", 17, QFont.Bold)
        p.setFont(f)
        p.drawText(r.adjusted(0, -12, 0, -12), Qt.AlignCenter, "n/a" if self.na else f"{self.value:.0f}%")
        f.setPointSize(9)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(theme.ACCENT))
        p.drawText(r.adjusted(0, 22, 0, 22), Qt.AlignCenter, self.label)
        f.setBold(False)
        f.setPointSize(8)
        p.setFont(f)
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(0, r.bottom() - 18, self.width(), 16), Qt.AlignCenter, self.sub)
        p.end()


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


def title(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("pageTitle")
    return lb


def chip(text: str) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("chip")
    return lb

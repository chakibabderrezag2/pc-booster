"""Store listing logos (Partner Center > Store listing > Store logos): python store/make_store_logos.py OUTDIR

9:16 poster art 1440x2160 (with the app name), 1:1 box art 2160x2160 and the 300x300 app tile icon.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap, QRadialGradient  # noqa: E402

app = QGuiApplication(["x"])  # native platform: offscreen has no fonts for the title
from pcbooster.ui.theme import app_icon  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)


def background(p: QPainter, w: int, h: int):
    p.fillRect(0, 0, w, h, QColor("#1b1b1b"))
    g = QRadialGradient(QPointF(w * 0.5, h * 0.38), max(w, h) * 0.55)
    g.setColorAt(0, QColor(96, 205, 255, 70))   # Windows accent blue, soft glow behind the icon
    g.setColorAt(1, QColor(96, 205, 255, 0))
    p.fillRect(0, 0, w, h, g)


def make(name: str, w: int, h: int, icon_frac: float, title: bool, plain: bool = False):
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    if not plain:
        background(p, w, h)
    s = int(min(w, h) * icon_frac)
    y = int(h * 0.38 - s / 2) if title else int((h - s) / 2)
    p.drawPixmap(int((w - s) / 2), y, app_icon(s).pixmap(s, s))
    if title:
        f = QFont("Segoe UI", -1, QFont.DemiBold)
        f.setPixelSize(int(w * 0.105))
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(0, y + s + h * 0.05, w, h * 0.12), Qt.AlignHCenter | Qt.AlignTop, "PC Booster")
    p.end()
    pm.save(str(out / f"{name}.png"))
    print(name, w, h)


make("PosterArt-1440x2160", 1440, 2160, 0.48, title=True)
make("BoxArt-2160x2160", 2160, 2160, 0.52, title=False)
make("AppTileIcon-300x300", 300, 300, 0.84, title=False, plain=True)

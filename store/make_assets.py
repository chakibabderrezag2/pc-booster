"""Render the MSIX logo images from the app icon: python store/make_assets.py OUTDIR"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap  # noqa: E402

app = QGuiApplication(["x", "-platform", "offscreen"])
from pcbooster.ui.theme import app_icon  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
for name, (w, h) in {"StoreLogo": (50, 50), "Square44x44Logo": (44, 44), "Square150x150Logo": (150, 150),
                     "Wide310x150Logo": (310, 150)}.items():
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    s = min(w, h) if name.startswith("Square44") or name == "StoreLogo" else int(min(w, h) * 0.66)
    p.drawPixmap(int((w - s) / 2), int((h - s) / 2), app_icon(s).pixmap(s, s))
    p.end()
    pm.save(str(out / f"{name}.png"))
print("assets written to", out)

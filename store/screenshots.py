"""Store screenshots: python store/screenshots.py OUTDIR  (run on a clean machine: no personal paths)."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["PCBOOSTER_HOME"] = tempfile.mkdtemp()
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pcbooster.core.config import Config  # noqa: E402
from pcbooster.ui import theme  # noqa: E402
from pcbooster.ui.main_window import MainWindow  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv)
app.setStyleSheet(theme.stylesheet())
w = MainWindow(Config())
w.config.settings.alerts_enabled = False
w.resize(1600, 1000)
w.show()
pages = [(0, "1-home"), (1, "2-processes"), (3, "3-boost"), (4, "4-activity"), (5, "5-settings")]


def shoot(i=0):
    if i < len(pages):
        idx, name = pages[i]
        w.nav_buttons[idx].click()
        QTimer.singleShot(1500, lambda: (w.grab().save(str(out / f"{name}.png")), shoot(i + 1)))
    else:
        w.quit()


QTimer.singleShot(6000, shoot)
app.exec()

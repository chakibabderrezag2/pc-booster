"""Store screenshots: python store/screenshots.py OUTDIR [en|fr|ar]

Run on a clean machine only (the GitHub runner in msix-test.yml), so no personal user name or paths show up.
Takes Home, Processes (with the details pane), Boost, Activity and Settings at 1600x1000.
Notepad is started and then ended through the app's own End task flow, so the Activity page has a real entry.
"""
import os
import shutil
import subprocess  # nosec B404 - starts Notepad on the CI machine only
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["PCBOOSTER_HOME"] = tempfile.mkdtemp()
from PySide6.QtCore import QLibraryInfo, Qt, QTimer, QTranslator  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from pcbooster import i18n  # noqa: E402

out = Path(sys.argv[1])
lang = sys.argv[2] if len(sys.argv) > 2 else "en"
out.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv)
i18n.init(lang)
if lang != "en":
    qt_tr = QTranslator(app)
    if qt_tr.load(f"qtbase_{lang}", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_tr)
if i18n.is_rtl():
    app.setLayoutDirection(Qt.RightToLeft)

from pcbooster.core.config import Config  # noqa: E402
from pcbooster.ui import theme  # noqa: E402
from pcbooster.ui.main_window import MainWindow  # noqa: E402

config = Config()
config.settings.language = lang
config.settings.alerts_enabled = False
app.setStyleSheet(theme.stylesheet())
w = MainWindow(config)
w.resize(1600, 1000)
w.show()

# Only on CI: on a real PC this would also close the user's own Notepad windows.
notepad = shutil.which("notepad.exe") if os.environ.get("CI") else None
if notepad:
    subprocess.Popen([notepad])  # nosec B603 - fixed system program


def end_notepad():
    """End Notepad the same way the user would (polite close), so Activity shows a real entry."""
    if not notepad:
        return
    snap = w.snap
    groups = [g for g in (snap.groups if snap else []) if g.key.lower() == "notepad.exe" and g.stoppable_pids]
    if groups:
        w._run_stop(groups, force=False)


def select_first_process(tries=10):
    t = w.processes.table
    if t.model().rowCount():
        t.setFocus()
        w.processes.select_row(0)
    if not t.selectionModel().selectedRows() and tries:
        QTimer.singleShot(200, lambda: select_first_process(tries - 1))


pages = [(0, "1-home", None), (1, "2-processes", select_first_process), (3, "3-boost", None),
         (4, "4-activity", None), (5, "5-settings", None)]


def shoot(i=0):
    if i < len(pages):
        idx, name, prep = pages[i]
        w.nav_buttons[idx].click()
        if prep:
            QTimer.singleShot(300, prep)
        QTimer.singleShot(2500, lambda: (w.grab().save(str(out / f"{name}.png")), shoot(i + 1)))
    else:
        w.quit()


QTimer.singleShot(5000, end_notepad)
QTimer.singleShot(12000, shoot)
app.exec()

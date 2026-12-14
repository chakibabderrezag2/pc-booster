"""Application entry: single instance, theme, main window."""
from __future__ import annotations

import ctypes
import getpass
import sys

from PySide6.QtCore import Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from .core.config import Config

SERVER = f"PCBooster-{getpass.getuser()}"


def _ping_existing(msg: bytes) -> bool:
    s = QLocalSocket()
    s.connectToServer(SERVER)
    if not s.waitForConnected(300):
        return False
    s.write(msg)
    s.waitForBytesWritten(300)
    s.disconnectFromServer()
    return True


def _selftest(path: str) -> int:
    """Non-GUI checks for the automated install test: packaging, StartupTask, one data snapshot."""
    import json
    import time

    from . import __version__
    from .core import packaged
    from .core.collector import Collector
    out = {"version": __version__, **packaged.selftest()}
    try:
        c = Collector(Config())
        c.collect()
        time.sleep(1)
        s = c.collect()
        out.update(groups=len(s.groups), ram_percent=round(s.ram_percent), gpu_available=s.gpu_available)
    except Exception as e:  # noqa: BLE001
        out["collector_error"] = f"{type(e).__name__}: {e}"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--selftest" in argv:
        return _selftest(argv[argv.index("--selftest") + 1])
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PCBooster.App")
    except Exception:  # nosec B110 - cosmetic (taskbar grouping) only
        pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(argv)
    app.setApplicationName("PC Booster")
    config = Config()
    from . import i18n
    code = i18n.init(config.settings.language)
    if code != "en":
        from PySide6.QtCore import QLibraryInfo, QTranslator
        qt_tr = QTranslator(app)
        if qt_tr.load(f"qtbase_{code}", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(qt_tr)
    if i18n.is_rtl():
        app.setLayoutDirection(Qt.RightToLeft)
    app.setQuitOnLastWindowClosed(False)

    replace = "--replace" in argv
    if _ping_existing(b"quit" if replace else b"show"):
        if not replace:
            return 0
        import time
        for _ in range(30):  # wait for the old copy to exit
            time.sleep(0.1)
            if not _ping_existing(b"noop"):
                break

    from .ui import theme
    from .ui.main_window import MainWindow

    app.setStyleSheet(theme.stylesheet())
    app.setWindowIcon(theme.app_icon())
    win = MainWindow(config, start_hidden="--minimized" in argv)

    QLocalServer.removeServer(SERVER)
    server = QLocalServer()
    server.listen(SERVER)

    def on_conn():
        c = server.nextPendingConnection()
        if c is None:
            return

        def read():
            data = bytes(c.readAll())
            if b"quit" in data:
                win.quit()
            elif b"show" in data:
                win.show_page_dashboard()
        c.readyRead.connect(read)

    server.newConnection.connect(on_conn)
    return app.exec()

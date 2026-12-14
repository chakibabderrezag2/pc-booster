"""Runs the Collector on its own thread so the UI never freezes."""
from __future__ import annotations

import traceback

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot

from ..core.collector import Collector
from ..core.config import Config


class CollectorWorker(QObject):
    snapshot = Signal(object)
    failed = Signal(str)

    def __init__(self, config: Config):
        super().__init__()
        self.config = config
        self.collector: Collector | None = None
        self.timer: QTimer | None = None

    @Slot()
    def start(self):
        self.collector = Collector(self.config)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(max(1, self.config.settings.refresh_seconds) * 1000)
        QTimer.singleShot(600, self.tick)

    @Slot()
    def tick(self):
        if self.collector is None:
            return
        try:
            self.snapshot.emit(self.collector.collect())
        except Exception:  # noqa: BLE001
            self.failed.emit(traceback.format_exc())

    @Slot(int)
    def set_interval(self, seconds: int):
        if self.timer:
            self.timer.setInterval(max(1, seconds) * 1000)

    @Slot()
    def stop(self):
        if self.timer:
            self.timer.stop()


class CollectorThread(QObject):
    refresh_now = Signal()
    interval = Signal(int)

    def __init__(self, config: Config):
        super().__init__()
        self.thread = QThread()
        self.thread.setObjectName("collector")
        self.worker = CollectorWorker(config)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.start)
        self.refresh_now.connect(self.worker.tick)
        self.interval.connect(self.worker.set_interval)

    def start(self):
        self.thread.start()

    def shutdown(self):
        self.thread.quit()
        self.thread.wait(3000)

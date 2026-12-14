"""Settings page: alerts, refresh, idle time, start with Windows, and the 'Always keep' list."""
from __future__ import annotations

from ..i18n import tr

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QListWidget, QPushButton, QScrollArea, QSpinBox, QVBoxLayout,
                               QWidget)

from .. import __version__, i18n
from . import theme
from .widgets import card, muted, section, title


class SettingsPage(QWidget):
    changed = Signal()                 # settings saved
    interval_changed = Signal(int)
    autostart_changed = Signal(bool)
    test_alert = Signal()
    language_changed = Signal(str)

    def __init__(self, config):
        super().__init__()
        self.config = config
        s = config.settings
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("transparent")
        scroll.viewport().setObjectName("transparent")
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(36, 26, 36, 20)
        lay.setSpacing(14)
        lay.addWidget(title(tr("Settings")))

        box = card()
        form = QFormLayout(box)
        form.setContentsMargins(18, 16, 18, 16)
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(24)
        self.alerts = QCheckBox(tr("Notify me when memory stays high"))
        self.alerts.setChecked(s.alerts_enabled)
        form.addRow(tr("Language"), self._language(s))
        form.addRow(tr("Alerts"), self.alerts)
        self.threshold = self._spin(50, 99, s.alert_threshold, " %")
        form.addRow(tr("Memory alert threshold"), self.threshold)
        self.alert_secs = self._spin(10, 600, s.alert_seconds, " " + tr("s"))
        form.addRow(tr("…for at least"), self.alert_secs)
        self.cooldown = self._spin(1, 240, s.alert_cooldown_min, " " + tr("min"))
        form.addRow(tr("At most one alert every"), self.cooldown)
        self.refresh = self._spin(1, 30, s.refresh_seconds, " " + tr("s"))
        form.addRow(tr("Refresh every"), self.refresh)
        self.idle = self._spin(5, 600, s.idle_minutes, " " + tr("min"))
        form.addRow(tr("'Not used' after"), self.idle)
        self.autostart = QCheckBox(tr("Start PC Booster with Windows (in the tray)"))
        self.autostart.setChecked(s.start_with_windows)
        form.addRow(tr("Startup"), self.autostart)
        test = QPushButton(tr("Send a test alert"))
        test.setMinimumHeight(34)
        test.setFixedWidth(180)
        form.addRow("", test)
        lay.addWidget(box)

        keep = card()
        kl = QVBoxLayout(keep)
        kl.setContentsMargins(18, 14, 18, 14)
        kl.addWidget(section(tr("Always keep")))
        kl.addWidget(muted(tr("These programs are never suggested for ending. Add one from Home (Keep) or "
                              "with a right-click on the Processes page.")))
        self.keep_list = QListWidget()
        kl.addWidget(self.keep_list, 1)
        row = QHBoxLayout()
        row.addStretch()
        rm = QPushButton(tr("Remove selected"))
        row.addWidget(rm)
        kl.addLayout(row)
        self.keep_list.setMinimumHeight(160)
        lay.addWidget(keep)
        about = card()
        al = QVBoxLayout(about)
        al.setContentsMargins(18, 14, 18, 14)
        al.addWidget(section(tr("About")))
        link = QLabel(f"PC Booster {__version__}  ·  {tr('MIT License')}  ·  "
                      f"<a style='color:{theme.ACCENT}' href='https://github.com/chakibabderrezag2/pc-booster'>"
                      f"{tr('Source code and updates')}</a>")
        link.setOpenExternalLinks(True)
        al.addWidget(link)
        priv = QLabel(tr("PC Booster does not send any information over the internet.") + "  "
                      f"<a style='color:{theme.ACCENT}' href='https://github.com/chakibabderrezag2/pc-booster/blob/main/"
                      f"PRIVACY.md'>{tr('Privacy policy')}</a>")
        priv.setOpenExternalLinks(True)
        priv.setProperty("muted", True)
        al.addWidget(priv)
        lay.addWidget(about)
        lay.addStretch()

        for w in (self.threshold, self.alert_secs, self.cooldown, self.refresh, self.idle):
            w.valueChanged.connect(self._save)
        self.alerts.toggled.connect(self._save)
        self.autostart.toggled.connect(self._autostart)
        rm.clicked.connect(self._remove_keep)
        test.clicked.connect(self.test_alert.emit)
        self.reload_keep()

    @staticmethod
    def _spin(lo, hi, val, suffix):
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(val)
        sp.setSuffix(suffix)
        sp.setButtonSymbols(QSpinBox.NoButtons)
        sp.setToolTip(tr("Type a value or use the mouse wheel / arrow keys"))
        sp.setFixedWidth(130)
        sp.setMinimumHeight(34)
        return sp

    def _language(self, s):
        box = QComboBox()
        box.addItem(tr("Same as Windows"), "auto")
        for code, name in i18n.LANGS.items():
            box.addItem(name, code)
        box.setCurrentIndex(max(0, box.findData(s.language)))
        box.setFixedWidth(200)

        def picked(_i):
            code = box.currentData()
            if code != self.config.settings.language:
                self.config.settings.language = code
                self.config.save()
                self.language_changed.emit(code)
        box.currentIndexChanged.connect(picked)
        return box

    def _save(self):
        s = self.config.settings
        old_refresh = s.refresh_seconds
        s.alerts_enabled = self.alerts.isChecked()
        s.alert_threshold = self.threshold.value()
        s.alert_seconds = self.alert_secs.value()
        s.alert_cooldown_min = self.cooldown.value()
        s.refresh_seconds = self.refresh.value()
        s.idle_minutes = self.idle.value()
        self.config.save()
        if s.refresh_seconds != old_refresh:
            self.interval_changed.emit(s.refresh_seconds)
        self.changed.emit()

    def _autostart(self, on):
        self.config.settings.start_with_windows = on
        self.config.save()
        self.autostart_changed.emit(on)

    def reload_keep(self):
        self.keep_list.clear()
        for k in self.config.settings.keep:
            self.keep_list.addItem(k)

    def _remove_keep(self):
        for it in self.keep_list.selectedItems():
            self.config.set_keep(it.text(), False)
        self.reload_keep()
        self.changed.emit()

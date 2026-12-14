"""Boost page: named lists of programs to stop together, e.g. before gaming."""
from __future__ import annotations

from ..i18n import ltr, tr

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from ..core.config import profile_description
from ..core.suggest import fmt_bytes
from . import theme
from .widgets import card, icon_button, muted, secondary, title

PROFILE_GLYPHS = {
    "Gaming": theme.G.GAME, "Video editing": theme.G.VIDEO, "Programming": theme.G.CODE,
    "Streaming": theme.G.BROADCAST, "Office & study": theme.G.BOOK, "Battery saver": theme.G.BATTERY,
}


def profile_icon(name):
    return theme.glyph_icon(PROFILE_GLYPHS.get(name, theme.G.STAR), theme.ACCENT, 16)


class BoostPage(QWidget):
    apply_requested = Signal(str)   # profile name

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.snap = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(36, 26, 36, 20)
        lay.setSpacing(12)
        lay.addWidget(title(tr("Boost")))
        lay.addWidget(secondary(tr("Pick what you're about to do. PC Booster ends the programs that get in the way "
                                   "of it. You always see the list first, and Windows programs are never touched.")))
        body = QHBoxLayout()
        body.setSpacing(14)

        left = card()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 12)
        ll.addWidget(muted(tr("Profiles"), wrap=False))
        self.profiles = QListWidget()
        self.profiles.setIconSize(QSize(18, 18))
        ll.addWidget(self.profiles, 1)
        pb = QHBoxLayout()
        self.new_btn = icon_button(theme.G.ADD, tr("New profile"))
        self.ren_btn = icon_button(theme.G.RENAME)
        self.ren_btn.setToolTip(tr("Rename profile"))
        self.del_btn = icon_button(theme.G.DELETE, "", "subtle")
        self.del_btn.setToolTip(tr("Delete profile"))
        pb.addWidget(self.new_btn, 1)
        pb.addWidget(self.ren_btn)
        pb.addWidget(self.del_btn)
        ll.addLayout(pb)
        left.setFixedWidth(280)
        body.addWidget(left)

        right = card()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(16, 14, 16, 14)
        rl.setSpacing(10)
        hdr = QHBoxLayout()
        self.pname = title("")
        hdr.addWidget(self.pname)
        hdr.addStretch()
        self.apply_btn = icon_button(theme.G.ROCKET, tr("Boost now"), "accent")
        hdr.addWidget(self.apply_btn)
        rl.addLayout(hdr)
        self.desc = secondary("")
        rl.addWidget(self.desc)
        self.running_lbl = muted("")
        rl.addWidget(self.running_lbl)
        self.programs = QListWidget()
        self.programs.setSelectionMode(QListWidget.ExtendedSelection)
        rl.addWidget(self.programs, 1)
        add = QHBoxLayout()
        self.add_combo = QComboBox()
        self.add_combo.setEditable(True)
        self.add_combo.setInsertPolicy(QComboBox.NoInsert)
        self.add_combo.lineEdit().setPlaceholderText(tr("Pick a running program or type an exe name, e.g. spotify.exe"))
        add.addWidget(self.add_combo, 1)
        self.add_btn = QPushButton(tr("Add"))
        self.rem_btn = icon_button(theme.G.DELETE, tr("Remove"), "subtle")
        add.addWidget(self.add_btn)
        add.addWidget(self.rem_btn)
        rl.addLayout(add)
        body.addWidget(right, 1)
        lay.addLayout(body, 1)

        self.profiles.currentTextChanged.connect(self._show_profile)
        self.new_btn.clicked.connect(self._new)
        self.ren_btn.clicked.connect(self._rename)
        self.del_btn.clicked.connect(self._delete)
        self.add_btn.clicked.connect(self._add)
        self.add_combo.lineEdit().returnPressed.connect(self._add)
        self.rem_btn.clicked.connect(self._remove)
        self.apply_btn.clicked.connect(lambda: self.current() and self.apply_requested.emit(self.current()))
        self.reload_profiles()

    def current(self) -> str | None:
        it = self.profiles.currentItem()
        return it.data(Qt.UserRole) if it else None   # stored (English) key; the text shown is translated

    def reload_profiles(self, select: str | None = None):
        sel = select or self.current()
        self.profiles.blockSignals(True)
        self.profiles.clear()
        order = list(PROFILE_GLYPHS)
        for n in sorted(self.config.profiles, key=lambda n: (order.index(n) if n in order else 99, n.lower())):
            it = QListWidgetItem(profile_icon(n), tr(n))
            it.setData(Qt.UserRole, n)
            self.profiles.addItem(it)
        self.profiles.blockSignals(False)
        items = [self.profiles.item(i) for i in range(self.profiles.count())
                 if sel and self.profiles.item(i).data(Qt.UserRole) == sel]
        self.profiles.setCurrentItem(items[0] if items else self.profiles.item(0))
        self._show_profile(self.current())

    def _show_profile(self, name):
        has = bool(name)
        for w in (self.apply_btn, self.add_btn, self.rem_btn, self.ren_btn, self.del_btn, self.add_combo):
            w.setEnabled(has)
        self.pname.setText(tr(name) if name else tr("No profile yet. Click New."))
        self.desc.setText(profile_description(name) if name else "")
        self.programs.clear()
        if not name:
            self.running_lbl.setText("")
            return
        running = self.snap.by_key() if self.snap else {}
        for exe in self.config.profiles.get(name, []):
            g = running.get(exe)
            it = QListWidgetItem(theme.icons().get(g.exe if g else ""),
                                 f"{g.display}  ({ltr(exe)})  ·  " + tr("running, {size}", size=fmt_bytes(g.ram)) if g
                                 else f"{ltr(exe)}  ·  " + tr("not running"))
            it.setData(Qt.UserRole, exe)
            if not g:
                it.setForeground(Qt.gray)
            self.programs.addItem(it)
        self._update_running_label()

    def _update_running_label(self):
        name = self.current()
        if not name or not self.snap:
            return
        by = self.snap.by_key()
        run = [by[e] for e in self.config.profiles.get(name, []) if e in by and not by[e].protected]
        ram = sum(g.stoppable_ram for g in run)
        self.running_lbl.setText(tr("Running now: {n} of {total} programs in this profile. Boosting frees about {size}.",
                                    n=len(run), total=len(self.config.profiles.get(name, [])), size=fmt_bytes(ram))
                                 if run else tr("None of the programs in this profile are running right now."))
        self.apply_btn.setEnabled(bool(run))

    def update_snapshot(self, snap):
        first = self.snap is None
        self.snap = snap
        if self.add_combo.view().isVisible() or self.add_combo.lineEdit().hasFocus():
            pass
        else:
            text = self.add_combo.currentText()
            self.add_combo.blockSignals(True)
            self.add_combo.clear()
            for g in sorted((g for g in snap.groups if not g.protected), key=lambda g: g.display.lower()):
                self.add_combo.addItem(theme.icons().get(g.exe), f"{g.display}  ({g.key})", g.key)
            self.add_combo.setEditText(text)
            self.add_combo.blockSignals(False)
        if first or self.isVisible():
            self._show_profile(self.current())

    def _new(self):
        name, ok = QInputDialog.getText(self, tr("New profile"), tr("Profile name:"))
        name = name.strip()
        if ok and name:
            if name in self.config.profiles:
                QMessageBox.information(self, tr("New profile"), tr("A profile with this name already exists."))
                return
            self.config.set_profile(name, [])
            self.reload_profiles(name)

    def _rename(self):
        old = self.current()
        if not old:
            return
        new, ok = QInputDialog.getText(self, tr("Rename profile"), tr("New name:"), text=old)
        if ok and new.strip() and new.strip() != old:
            self.config.rename_profile(old, new.strip())
            self.reload_profiles(new.strip())

    def _delete(self):
        name = self.current()
        if name and QMessageBox.question(self, tr("Delete profile"), tr("Delete the profile '{name}'?", name=tr(name))) == QMessageBox.Yes:
            self.config.delete_profile(name)
            self.reload_profiles()

    def _add(self):
        name = self.current()
        if not name:
            return
        idx = self.add_combo.currentIndex()
        text = self.add_combo.currentText().strip()
        exe = self.add_combo.itemData(idx) if idx >= 0 and self.add_combo.itemText(idx) == text else None
        if not exe:
            exe = text.split("(")[-1].rstrip(")").strip() if "(" in text else text
        exe = exe.lower()
        if not exe:
            return
        if not exe.endswith(".exe"):
            exe += ".exe"
        self.add_program(name, exe)
        self.add_combo.setEditText("")

    def add_program(self, profile: str, exe: str):
        progs = list(self.config.profiles.get(profile, []))
        if exe not in progs:
            progs.append(exe)
            self.config.set_profile(profile, progs)
        if profile == self.current():
            self._show_profile(profile)

    def _remove(self):
        name = self.current()
        sel = {it.data(Qt.UserRole) for it in self.programs.selectedItems()}
        if name and sel:
            self.config.set_profile(name, [p for p in self.config.profiles.get(name, []) if p not in sel])
            self._show_profile(name)

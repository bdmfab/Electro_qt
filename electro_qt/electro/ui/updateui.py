"""Update check / update from GitHub releases in the main window (the logic is electro/updater.py)."""
from __future__ import annotations
import os
import sys
import tempfile
import time
from PySide6.QtCore import QObject, QProcess, QSettings, QThread, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton,
                               QVBoxLayout)
from .. import errlog, updater, __version__


def _settings():
    return QSettings("Electro_qt", "Electro_qt")


class _CheckThread(QThread):
    done = Signal(object)

    def run(self):
        self.done.emit(updater.latest_release())


class UpdateDialog(QDialog):
    """What's new + Update now / Later / Skip this version / release page."""
    def __init__(self, parent, rel, can_apply):
        super().__init__(parent)
        self.setWindowTitle("Update available")
        self.resize(620, 420)
        self.choice = "later"
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"<b>Electro_qt {rel['version']}</b> is available (this is {__version__})."))
        notes = QPlainTextEdit(rel["notes"] or "(no release notes)")
        notes.setReadOnly(True)
        lay.addWidget(notes, 1)
        if not can_apply:
            lay.addWidget(QLabel("This copy is not run from source, so it cannot update itself: "
                                 "download the new version from the release page."))
        row = QHBoxLayout()
        for text, ch in (("Update now", "update"), ("Open release page", "page"), ("Skip this version", "skip"),
                         ("Later", "later")):
            b = QPushButton(text)
            if ch == "update":
                b.setDefault(True); b.setEnabled(can_apply and bool(rel["zip_url"]))
            b.clicked.connect(lambda _=False, c=ch: self._pick(c))
            row.addWidget(b)
        lay.addLayout(row)

    def _pick(self, ch):
        self.choice = ch
        self.accept()


class UpdateMixin:
    def start_update_check(self):
        """At start: a quiet background check, at most once a day, unless switched off."""
        s = _settings()
        if str(s.value("updates/check", "true")).lower() != "true":
            return
        if str(s.value("updates/last", "")) == time.strftime("%Y-%m-%d"):
            return
        QTimer.singleShot(3000, lambda: self._check_updates(manual=False))

    def on_check_updates(self):
        self._check_updates(manual=True)

    def on_toggle_update_check(self, on):
        _settings().setValue("updates/check", "true" if on else "false")

    def _check_updates(self, manual):
        self._update_manual = manual
        if manual:
            self.statusBar().showMessage("Checking for updates...")
        t = _CheckThread(self)
        t.done.connect(self._update_result)
        t.finished.connect(t.deleteLater)
        self._update_thread = t
        t.start()

    def _update_result(self, rel):
        s = _settings()
        manual = getattr(self, "_update_manual", False)
        if rel is None:
            if manual:
                QMessageBox.information(self, "Updates", "Could not reach GitHub to look for a new version (offline, "
                                        "or the repository has no release yet).")
            errlog.info("Update check: no answer from GitHub")
            return
        s.setValue("updates/last", time.strftime("%Y-%m-%d"))
        errlog.info(f"Update check: latest release {rel['tag']}, running {__version__}")
        if not updater.is_newer(rel["version"], __version__):
            if manual:
                QMessageBox.information(self, "Updates", f"Electro_qt {__version__} is the latest version.")
            return
        if not manual and str(s.value("updates/skip", "")) == rel["version"]:
            return
        self._show_update(rel)

    def _show_update(self, rel):
        can = not getattr(sys, "frozen", False)
        dlg = UpdateDialog(self, rel, can)
        dlg.exec()
        if dlg.choice == "skip":
            _settings().setValue("updates/skip", rel["version"])
        elif dlg.choice == "page" and rel["page"]:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl(rel["page"]))
        elif dlg.choice == "update":
            self._apply_update(rel)

    def _apply_update(self, rel):
        from .resultdlg import BusyDialog
        root = os.path.dirname(os.path.dirname(os.path.abspath(updater.__file__)))
        if not os.access(root, os.W_OK):
            QMessageBox.warning(self, "Update", f"The program folder cannot be written:\n{root}")
            return
        busy = BusyDialog(self, "Updating", f"Downloading Electro_qt {rel['version']}...")
        busy.show()
        tmp = os.path.join(tempfile.mkdtemp(prefix="electro_update_"), rel["zip_name"])
        try:
            def prog(done, total):
                busy.step(f"Downloading Electro_qt {rel['version']}... {done // 1024} kB", done, total or None)
            updater.download(rel["zip_url"], tmp, prog)
            have = updater.zip_version(tmp)
            if not have:
                busy.close()
                QMessageBox.warning(self, "Update", "The release file has no electro/__init__.py in it, so it is "
                                    "not an Electro_qt program zip. Nothing was changed.")
                return
            if not updater.is_newer(have, __version__):
                busy.close()
                QMessageBox.warning(self, "Update", f"The release file contains version {have}, which is not newer "
                                    f"than {__version__}. Nothing was changed. (The release tag and "
                                    "electro/__init__.py should have the same version.)")
                return
            busy.step("Installing...")
            n, backup = updater.apply_zip(tmp, root, __version__)
        except Exception as e:                           # noqa: BLE001 - say what went wrong, keep the old version
            errlog.exception("Update")
            busy.close()
            QMessageBox.warning(self, "Update failed", f"{type(e).__name__}: {e}\n\nNothing was changed that "
                                "could not be restored; see the error log.")
            return
        busy.close()
        errlog.info(f"Updated to {rel['version']}: {n} file(s); backup {backup}")
        msg = f"Updated to {rel['version']} ({n} files). The previous files are in\n{backup}\n\n"
        if self._dirty():
            QMessageBox.information(self, "Updated", msg + "Save your project, then restart Electro_qt to use it.")
            return
        if QMessageBox.question(self, "Updated", msg + "Restart now?") == QMessageBox.StandardButton.Yes:
            QProcess.startDetached(sys.executable, list(sys.argv))
            self.close()

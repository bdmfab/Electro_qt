"""Export verification: what was written, where, and anything to watch out for."""
from __future__ import annotations
import os
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QPushButton, QStyle)


class ExportResultDialog(QDialog):
    def __init__(self, parent, title, files, summary="", warnings=()):
        """files = [path]; summary = one line (counts); warnings = [text] shown in an orange box."""
        super().__init__(parent)
        self.setWindowTitle(title)
        lay = QVBoxLayout(self)
        head = QLabel(f"<b>{summary or f'{len(files)} file(s) written'}</b>")
        head.setWordWrap(True)
        lay.addWidget(head)
        folder = os.path.dirname(files[0]) if files else ""
        if folder:
            where = QLabel(f"Folder: {folder}")
            where.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            where.setWordWrap(True)
            lay.addWidget(where)
        box = QListWidget()
        for f in files:
            try:
                kb = os.path.getsize(f) / 1024
                box.addItem(f"{os.path.basename(f)}    ({kb:,.0f} KB)")
            except OSError:
                box.addItem(f"{os.path.basename(f)}    (NOT FOUND)")
        lay.addWidget(box, 1)
        if warnings:
            w = QLabel("<b>Check:</b><br>" + "<br>".join(w.replace("<", "&lt;") for w in warnings))
            w.setWordWrap(True)
            w.setStyleSheet("background:#fff1d6; color:#5a3b00; border:1px solid #e0a030; padding:6px;")
            lay.addWidget(w)
        row = QHBoxLayout()
        op = QPushButton("Open folder")
        op.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(folder)))
        op.setEnabled(bool(folder))
        ok = QPushButton("OK"); ok.setDefault(True); ok.clicked.connect(self.accept)
        row.addWidget(op); row.addStretch(); row.addWidget(ok)
        lay.addLayout(row)
        self.resize(520, 120 + 24 * min(max(len(files), 3), 14) + (90 if warnings else 0))


class ExportProgressDialog(QDialog):
    """Shown while an export runs: the files being made (done ones ticked) and a progress bar."""
    def __init__(self, parent, title, names):
        super().__init__(parent)
        from PySide6.QtWidgets import QProgressBar
        self.setWindowTitle(title)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.resize(460, 300)
        self.names = list(names)
        lay = QVBoxLayout(self)
        self.head = QLabel("Starting...")
        lay.addWidget(self.head)
        self.box = QListWidget()
        for n in self.names:
            self.box.addItem(f"      {n}")
        lay.addWidget(self.box, 1)
        self.bar = QProgressBar()
        self.bar.setRange(0, max(1, len(self.names)))
        lay.addWidget(self.bar)

    def start(self, i):
        """File i is being made."""
        from PySide6.QtWidgets import QApplication
        self.head.setText(f"Creating {self.names[i]}  ({i + 1} of {len(self.names)})")
        self.box.item(i).setText(f"  ->  {self.names[i]}")
        self.box.setCurrentRow(i)
        self.bar.setValue(i)
        QApplication.processEvents()

    def file_done(self, i):
        from PySide6.QtWidgets import QApplication
        self.box.item(i).setText(f"  OK  {self.names[i]}")
        self.bar.setValue(i + 1)
        QApplication.processEvents()


class BusyDialog(QDialog):
    """A small "something is happening" window with a moving bar, for work that blocks the screen (opening a job)."""
    def __init__(self, parent, title, text=""):
        super().__init__(parent)
        from PySide6.QtWidgets import QProgressBar
        self.setWindowTitle(title)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.resize(420, 110)
        lay = QVBoxLayout(self)
        self.head = QLabel(text)
        self.head.setWordWrap(True)
        lay.addWidget(self.head)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)                    # busy bar until a total is known
        lay.addWidget(self.bar)

    def step(self, text, done=None, total=None):
        from PySide6.QtWidgets import QApplication
        self.head.setText(text)
        if total:
            self.bar.setRange(0, total); self.bar.setValue(done or 0)
        QApplication.processEvents()

    def begin(self, text):
        self.show(); self.step(text)

"""File > Scripts...: the Python script run before / after each event, and the log of what ran."""
from __future__ import annotations
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit, QPushButton, QCheckBox,
                               QSpinBox, QFileDialog, QDialogButtonBox, QPlainTextEdit)
from .. import hooks


class ScriptsDialog(QDialog):
    def __init__(self, parent, cfg, log):
        super().__init__(parent)
        self.setWindowTitle("Scripts")
        self.resize(900, 560)
        self.cfg = cfg
        self.enabled = QCheckBox("Run scripts")
        self.enabled.setChecked(bool(cfg.get("enabled", True)))
        self.python = QLineEdit(cfg.get("python", ""))
        self.python.setPlaceholderText(f"blank = {hooks.python_exe({}) or 'python3 / python on the PATH'}")
        pb = QPushButton("Browse..."); pb.clicked.connect(lambda: self._browse(self.python))
        self.timeout = QSpinBox(); self.timeout.setRange(1, 3600); self.timeout.setSuffix(" s")
        self.timeout.setValue(int(cfg.get("timeout", hooks.DEFAULT_TIMEOUT)))
        grid = QGridLayout()
        grid.addWidget(QLabel("Python"), 0, 0); grid.addWidget(self.python, 0, 1, 1, 2); grid.addWidget(pb, 0, 3)
        grid.addWidget(QLabel("Time limit per script"), 1, 0); grid.addWidget(self.timeout, 1, 1)
        for c, t in ((1, "Pre (before the event)"), (2, "Post (after the event)")):
            grid.addWidget(QLabel(f"<b>{t}</b>"), 2, c)
        self.edits = {}
        for r, (ev, label) in enumerate(hooks.EVENTS):
            grid.addWidget(QLabel(label), 3 + r, 0)
            for c, ph in ((1, "pre"), (2, "post")):
                row = QHBoxLayout()
                le = QLineEdit(hooks.script_for(cfg, ev, ph)); le.setPlaceholderText("(none)")
                b = QPushButton("..."); b.setMaximumWidth(34)
                b.clicked.connect(lambda _=False, w=le: self._browse(w, "Python script (*.py);;All files (*)"))
                row.addWidget(le); row.addWidget(b)
                grid.addLayout(row, 3 + r, c)
                self.edits[(ev, ph)] = le
        note = QLabel("A script is run as  python script.py EVENT PHASE PROJECT_FILE  (also ELECTRO_EVENT, ELECTRO_PHASE, "
                      "ELECTRO_PROJECT, ELECTRO_LIBRARY, ELECTRO_PROFILES in its environment). Pre scripts that fail stop "
                      "Number wires and ask before Shutdown; library / profiles saves and Startup only warn. The project "
                      "is saved before Number wires scripts run. Library and profiles scripts run once after a burst of "
                      "saves. Leave a box empty for no script.")
        note.setWordWrap(True)
        self.log = QPlainTextEdit(log); self.log.setReadOnly(True)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        root = QVBoxLayout(self)
        root.addWidget(self.enabled); root.addLayout(grid); root.addWidget(note)
        root.addWidget(QLabel("Log of this session:")); root.addWidget(self.log, 1); root.addWidget(bb)

    def _browse(self, le, flt="All files (*)"):
        p, _ = QFileDialog.getOpenFileName(self, "Choose", le.text(), flt)
        if p:
            le.setText(p)

    def result_config(self):
        cfg = dict(self.cfg)
        cfg["enabled"] = self.enabled.isChecked()
        cfg["python"] = self.python.text().strip()
        cfg["timeout"] = self.timeout.value()
        cfg["events"] = {ev: {ph: self.edits[(ev, ph)].text().strip() for ph in ("pre", "post")}
                         for ev, _ in hooks.EVENTS}
        return cfg

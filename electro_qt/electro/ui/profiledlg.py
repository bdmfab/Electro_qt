"""Profile editor (Library > Profiles...): families of parts with their part-number lists, link and footprint."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QListWidget, QLineEdit, QPlainTextEdit,
                               QDoubleSpinBox, QComboBox, QPushButton, QDialogButtonBox, QLabel, QMessageBox)
from .. import profiles as pf


class ProfilesDialog(QDialog):
    def __init__(self, parent, block_names):
        super().__init__(parent)
        self.setWindowTitle("Profiles")
        self.resize(760, 520)
        self.profs = {n: dict(p, parts=list(p["parts"])) for n, p in pf.load().items()}
        self.blocks = sorted(block_names)
        self.cur = None
        self.lst = QListWidget()
        self.lst.setMaximumWidth(230)
        self.name = QLineEdit()
        self.block = QComboBox(); self.block.setEditable(True); self.block.addItems(self.blocks)
        self.mfr = QLineEdit(); self.link = QLineEdit()
        self.parts = QPlainTextEdit()
        self.parts.setPlaceholderText("One part number per line")
        self.parts.setToolTip("The part numbers of this family. Each placed part keeps its own number.")
        self.size = {}
        for k in ("width", "height", "depth", "rail_cl"):
            sp = QDoubleSpinBox(); sp.setDecimals(3); sp.setRange(-5000, 5000)
            self.size[k] = sp
        self.mount = QComboBox(); self.mount.addItem("DIN rail", "rail"); self.mount.addItem("Back plate (screws)", "plate")
        form = QFormLayout()
        form.addRow("Profile name", self.name)
        form.addRow("Block", self.block)
        form.addRow("Manufacturer", self.mfr)
        form.addRow("Hyperlink", self.link)
        form.addRow("Part numbers", self.parts)
        form.addRow("Width (in)", self.size["width"]); form.addRow("Height (in)", self.size["height"])
        form.addRow("Depth (in)", self.size["depth"]); form.addRow("Mounting", self.mount)
        form.addRow("Rail centre line offset (in)", self.size["rail_cl"])
        note = QLabel("Width / height 0 = no footprint: the profile only keeps part numbers and the link "
                      "(for parts that are not on the back plate).")
        note.setWordWrap(True)
        new = QPushButton("New"); dele = QPushButton("Delete")
        new.clicked.connect(self._new); dele.clicked.connect(self._delete)
        left = QVBoxLayout(); left.addWidget(self.lst); b = QHBoxLayout(); b.addWidget(new); b.addWidget(dele); left.addLayout(b)
        right = QVBoxLayout(); right.addLayout(form); right.addWidget(note)
        top = QHBoxLayout(); top.addLayout(left); top.addLayout(right, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._ok); bb.rejected.connect(self.reject)
        root = QVBoxLayout(self); root.addLayout(top); root.addWidget(bb)
        self._fill()
        self.lst.currentTextChanged.connect(self._select)
        if self.lst.count():
            self.lst.setCurrentRow(0)

    def _fill(self, pick=None):
        self.lst.blockSignals(True)
        self.lst.clear()
        self.lst.addItems(sorted(self.profs, key=str.lower))
        self.lst.blockSignals(False)
        if pick:
            items = self.lst.findItems(pick, Qt.MatchFlag.MatchExactly)
            if items:
                self.lst.setCurrentItem(items[0])

    def _store(self):
        """Write the form back into the profile being edited (renaming it if its name changed)."""
        if self.cur is None or self.cur not in self.profs:
            return True
        name = self.name.text().strip() or self.cur
        if name != self.cur and name in self.profs:
            QMessageBox.warning(self, "Profiles", f"There is already a profile called {name}.")
            return False
        p = self.profs.pop(self.cur)
        p.update(block=self.block.currentText().strip(), manufacturer=self.mfr.text().strip(),
                 hyperlink=self.link.text().strip(), parts=pf.parse_parts(self.parts.toPlainText()),
                 mounting=self.mount.currentData(), **{k: sp.value() for k, sp in self.size.items()})
        p["part_number"] = p["parts"][0] if p["parts"] else ""
        self.profs[name] = p
        self.cur = name
        return True

    def _select(self, name):
        if name == self.cur:
            return
        if not self._store():
            self.lst.blockSignals(True)
            items = self.lst.findItems(self.cur, Qt.MatchFlag.MatchExactly)
            if items:
                self.lst.setCurrentItem(items[0])
            self.lst.blockSignals(False)
            return
        self._fill(name)
        self.cur = name
        p = self.profs.get(name)
        if p is None:
            return
        self.name.setText(name); self.block.setCurrentText(p["block"]); self.mfr.setText(p["manufacturer"])
        self.link.setText(p["hyperlink"]); self.parts.setPlainText("\n".join(p["parts"]))
        self.mount.setCurrentIndex(max(0, self.mount.findData(p["mounting"])))
        for k, sp in self.size.items():
            sp.setValue(p[k])

    def _new(self):
        if not self._store():
            return
        n, i = "New profile", 2
        while n in self.profs:
            n, i = f"New profile ({i})", i + 1
        self.profs[n] = {"block": "", "manufacturer": "", "part_number": "", "parts": [], "hyperlink": "", "width": 0.0,
                         "height": 0.0, "depth": 0.0, "mounting": "rail", "rail_cl": 0.0}
        self.cur = None
        self._fill(n)
        self._select(n)

    def _delete(self):
        if self.cur in self.profs:
            del self.profs[self.cur]
            self.cur = None
            self._fill()
            if self.lst.count():
                self.lst.setCurrentRow(0)

    def _ok(self):
        if self._store():
            self.accept()

    def result_profiles(self):
        return self.profs

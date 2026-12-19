"""Wire number dialog: auto / override / locked / clear / goto."""
from __future__ import annotations
from PySide6.QtWidgets import (QDialog, QFormLayout, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit, QDialogButtonBox,
                               QLabel)
from .. import wiretypes

UNITS = ["", "AWG", "MCM", "IEC", "mm²"]


class SizeTypeFields:
    """Size (text + unit) and Type of one wire. Blank = use the wire layer's default (shown as the placeholder)."""
    def __init__(self, cur=("", "", ""), default=("", "")):
        self.size = QLineEdit(cur[0]); self.size.setPlaceholderText(default[0] or "default")
        self.unit = QComboBox(); self.unit.addItems(UNITS)
        self.unit.setCurrentIndex(max(0, self.unit.findText(cur[1])))
        self.type = QComboBox(); self.type.setEditable(True)
        self.type.addItems([""] + wiretypes.load())
        self.type.setCurrentText(cur[2])
        self.type.lineEdit().setPlaceholderText(default[1] or "default")

    def add_to(self, form):
        row = QHBoxLayout(); row.addWidget(self.size, 1); row.addWidget(self.unit)
        form.addRow("Size", row)
        form.addRow("Type", self.type)
        form.addRow(QLabel("Blank = the wire layer's default (Wires dialog)."))

    def values(self):
        """-> (size, unit, type); the unit only counts with a size."""
        s = self.size.text().strip()
        t = self.type.currentText().strip()
        wiretypes.add([t])
        return s, (self.unit.currentText() if s else ""), t


class WireSizeDialog(QDialog):
    def __init__(self, parent, cur=("", "", ""), default=("", "")):
        super().__init__(parent)
        self.setWindowTitle("Wire size / type")
        self.fields = SizeTypeFields(cur, default)
        form = QFormLayout()
        self.fields.add_to(form)
        form.addRow(QLabel("Applies to the whole wire (every connected segment, and across sheets through connectors)."))
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self); lay.addLayout(form); lay.addWidget(bb)

    def values(self):
        return self.fields.values()


class WireNumberDialog(QDialog):
    def __init__(self, parent, mode="auto", value="", others=(), cur=("", "", ""), default=("", "")):
        """others = [(label, line_id)]: the numbered wires a goto can be tied to. cur / default: the wire's own
        size / unit / type and the layer's (size, type)."""
        super().__init__(parent)
        self.setWindowTitle("Wire number")
        self.mode = QComboBox()
        for text, v in (("Automatic (set by Update wire numbers)", "auto"),
                        ("Override (my number; the sequence goes on)", "override"),
                        ("Locked (never changed)", "locked"),
                        ("Clear (no number at all)", "clear"),
                        ("Goto (this wire is the To; pick the From wire. From / To connectors named NUMBER-1, -2 ...)", "goto")):
            if v == "goto" and not others:
                continue
            self.mode.addItem(text, v)
        if mode == "ignore":
            mode = "clear"
        self.mode.setCurrentIndex(max(0, self.mode.findData(mode)))
        self.value = QLineEdit(value)
        self.other = QComboBox()
        for label, lid in others:
            self.other.addItem(label, lid)
        self.mode.currentIndexChanged.connect(self._sync)
        form = QFormLayout()
        form.addRow("Mode", self.mode); form.addRow("Number", self.value); form.addRow("From wire", self.other)
        form.addRow(QLabel("Applies to the whole wire (every connected segment)."))
        self.sizes = SizeTypeFields(cur, default)
        self.sizes.add_to(form)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self); lay.addLayout(form); lay.addWidget(bb)
        self._sync()

    def size_values(self):
        return self.sizes.values()

    def _sync(self):
        m = self.mode.currentData()
        self.value.setEnabled(m in ("override", "locked"))
        self.other.setEnabled(m == "goto")

    def values(self):
        """-> (mode, value, line id to tie to or None)"""
        mode = self.mode.currentData()
        if mode == "clear":
            return "ignore", "", None                # blank number, never numbered automatically
        if mode == "goto":
            return "goto", "", self.other.currentData()
        return mode, ("" if mode == "auto" else self.value.text().strip()), None

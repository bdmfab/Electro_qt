"""Dialogs for the extra BOM lines: the marker placed on a sheet (BomItemDialog) and the project's addendum table
(AddendumDialog)."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QLineEdit, QDoubleSpinBox,
                               QCheckBox, QDialogButtonBox, QLabel, QTableWidget, QTableWidgetItem, QPushButton,
                               QCompleter, QHeaderView)

UNITS = ["", "ft", "in", "m", "mm", "ea", "pk"]


def _unit_box(unit=""):
    cb = QComboBox(); cb.setEditable(True); cb.addItems(UNITS)
    cb.setCurrentText(unit)
    cb.setMaximumWidth(90)
    return cb


class BomItemDialog(QDialog):
    """Part number (pick from the ones already used, or type a new one), manufacturer, description, hyperlink,
    quantity per marker with its unit, and whether the BOM adds this marker to the others of the same part."""
    def __init__(self, parent, known, item=None):
        super().__init__(parent)
        self.setWindowTitle("BOM item")
        self.known = known
        self.pn = QComboBox(); self.pn.setEditable(True)
        self.pn.addItems(sorted(known, key=str.lower))
        self.pn.setCurrentText(item.pn if item else "")
        comp = QCompleter(sorted(known, key=str.lower), self)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)           # type any part of it
        self.pn.setCompleter(comp)
        self.pn.setToolTip("Pick a part number already used (or type a new one): the other fields fill in")
        self.mfr = QLineEdit(item.mfr if item else "")
        self.desc = QLineEdit(item.desc if item else "")
        self.link = QLineEdit(item.link if item else "")
        self.qty = QDoubleSpinBox(); self.qty.setRange(0, 1e7); self.qty.setDecimals(3)
        self.qty.setValue(item.qty if item else 1.0)
        self.unit = _unit_box(item.unit if item else "")
        self.comb = QCheckBox("Combine with the other combining items of this part number in the BOM")
        self.comb.setChecked(bool(item.combine) if item else False)
        self.comb.setToolTip("Off: this marker is its own BOM line.\nOn: markers with the same part number, "
                             "manufacturer and unit are added up into one BOM line.")
        qrow = QHBoxLayout(); qrow.addWidget(self.qty); qrow.addWidget(self.unit); qrow.addStretch()
        form = QFormLayout()
        form.addRow("Part number", self.pn)
        form.addRow("Manufacturer", self.mfr)
        form.addRow("Description", self.desc)
        form.addRow("Hyperlink", self.link)
        form.addRow("Quantity here", qrow)
        form.addRow(self.comb)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._ok); bb.rejected.connect(self.reject)
        root = QVBoxLayout(self); root.addLayout(form); root.addWidget(bb)
        self.resize(520, root.sizeHint().height())
        self.pn.currentTextChanged.connect(self._picked)
        self._item = item

    def _picked(self, text):
        k = self.known.get(text.strip())
        if k is None:
            return
        for w, key in ((self.mfr, "mfr"), (self.desc, "desc"), (self.link, "link")):
            if not w.text().strip():                              # never overwrite what was typed
                w.setText(k[key])
        if not self.unit.currentText().strip():
            self.unit.setCurrentText(k["unit"])
        if self._item is None and self.qty.value() == 1.0:
            self.qty.setValue(k["qty"])

    def _ok(self):
        if not self.pn.currentText().strip():
            self.pn.setFocus(); return
        self.accept()

    def result_values(self):
        return dict(pn=self.pn.currentText().strip(), mfr=self.mfr.text().strip(), desc=self.desc.text().strip(),
                    link=self.link.text().strip(), qty=self.qty.value(), unit=self.unit.currentText().strip(),
                    combine=self.comb.isChecked())


class AddendumDialog(QDialog):
    """The project's BOM addendum: lines that are always in the BOM (hardware, labels, spares ...)."""
    COLS = ["Part number", "Manufacturer", "Description", "Hyperlink", "Qty", "Unit", "Note"]

    def __init__(self, parent, rows, known=None):
        super().__init__(parent)
        from .. import model as m
        self._m = m
        self.setWindowTitle("BOM addendum")
        self.resize(900, 400)
        self.table = QTableWidget(0, len(self.COLS))
        self.table.setHorizontalHeaderLabels(self.COLS)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for r in rows:
            self._add(r)
        add = QPushButton("Add line"); rem = QPushButton("Delete line")
        add.clicked.connect(lambda: self._add(m.BomExtra())); rem.clicked.connect(self._del)
        note = QLabel("These lines are added to every BOM export, in the project. Lines with the same part number, "
                      "manufacturer and unit as a combining BOM item are added into it.")
        note.setWordWrap(True)
        btn = QHBoxLayout(); btn.addWidget(add); btn.addWidget(rem); btn.addStretch()
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        root = QVBoxLayout(self); root.addWidget(note); root.addWidget(self.table); root.addLayout(btn); root.addWidget(bb)

    def _add(self, r):
        i = self.table.rowCount()
        self.table.insertRow(i)
        for c, v in enumerate((r.pn, r.mfr, r.desc, r.link, f"{r.qty:g}", r.unit, r.note)):
            self.table.setItem(i, c, QTableWidgetItem(v))
        self.table.setCurrentCell(i, 0)

    def _del(self):
        r = self.table.currentRow()
        if r >= 0:
            self.table.removeRow(r)

    def result_rows(self):
        out = []
        for i in range(self.table.rowCount()):
            t = [(self.table.item(i, c).text().strip() if self.table.item(i, c) else "") for c in range(7)]
            try:
                q = float(t[4] or 1)
            except ValueError:
                q = 1.0
            if t[0]:
                out.append(self._m.BomExtra(t[0], t[1], t[2], t[3], q, t[5], t[6]))
        return out

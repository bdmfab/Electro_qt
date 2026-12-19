"""Wires: the wire sets the W tool draws and everything about the wire layers they use. A set is a name, a
numbering scheme, and 1-4 wires (several only for the AC schemes, which use the phase); each wire has a label
(L1, L2, N, PE...), its layer, colour, line type, line weight and whether it gets a wire number. The layers are
created and kept in step from here (wires.sync_layers); the Layers dialog no longer shows wire layers."""
from __future__ import annotations
from collections import OrderedDict
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QVBoxLayout, QFormLayout, QGridLayout, QLabel, QListWidget,
                               QPushButton, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QCheckBox,
                               QDialogButtonBox, QMessageBox)
from .. import model as m
from .. import wires, wiretypes
from .items import PALETTE, aci_color, LINEWEIGHTS
from .layers import PRESETS, LINETYPES
from .schemedlg import SchemeDialog

MAXW = 4
UNITS = ["", "AWG", "MCM", "IEC", "mm²"]


def _swatch(n):
    pm = QPixmap(14, 14); pm.fill(aci_color(n)); return QIcon(pm)


class WiresDialog(QDialog):
    def __init__(self, parent, presets, layers, schemes=None, rules=(), used_layers=()):
        super().__init__(parent)
        self.setWindowTitle("Wires")
        self.resize(1240, 500)
        self.wire_types = wiretypes.load()
        self.layers_now = layers
        self.schemes = dict(schemes or {})
        self.rules = list(rules)
        self.used_layers = set(used_layers)
        self.entries, self.origs = [], []
        for p in presets.values():
            self.entries.append(m.MultilinePreset(p.name, list(p.layers), p.spacing, list(p.colors), list(p.labels),
                                                  p.scheme, list(p.linetypes), list(p.weights), list(p.numbered),
                                                  list(p.sizes), list(p.size_units), list(p.types),
                                                  list(p.show_sizes), list(p.show_types)))
            self.origs.append(list(p.layers))
        self._row, self._loading, self._prev = -1, False, 0
        self.items = []

        self.list = QListWidget()
        add, rem = QPushButton("Add"), QPushButton("Delete")
        add.clicked.connect(self.on_add); rem.clicked.connect(self.on_delete)
        left = QVBoxLayout(); left.addWidget(self.list)
        row = QHBoxLayout(); row.addWidget(add); row.addWidget(rem); left.addLayout(row)

        self.name = QLineEdit()
        self.scheme = QComboBox()
        self.pattern = QLineEdit(); self.pattern.setReadOnly(True)
        self.count = QSpinBox(); self.count.setRange(1, MAXW)
        self.spacing = QDoubleSpinBox(); self.spacing.setDecimals(3); self.spacing.setRange(0.0, 5.0)
        self.spacing.setSingleStep(0.025); self.spacing.setSpecialValueText("Sheet row pitch")
        self.count_row_label = QLabel("Wires drawn together")
        self.spacing_row_label = QLabel("Spacing")
        form = QFormLayout()
        form.addRow("Name", self.name)
        form.addRow("Numbering scheme", self.scheme)
        form.addRow("Pattern", self.pattern)
        form.addRow(self.count_row_label, self.count)
        form.addRow(self.spacing_row_label, self.spacing)

        grid = QGridLayout()
        for c, t in enumerate(("", "Label", "Layer", "Color", "Line type", "Weight", "Number", "Default size", "Unit", "Default type",
                               "Show size", "Show type")):
            grid.addWidget(QLabel(t), 0, c)
        self.rowlabels, self.labels, self.lays, self.colors, self.types, self.weights, self.nums = ([] for _ in range(7))
        self.sizes, self.units, self.wtypes, self.show_sz, self.show_ty = ([] for _ in range(5))
        for i in range(MAXW):
            rl = QLabel("Top / left wire" if i == 0 else f"Wire {i + 1}")
            lab = QLineEdit(); lab.setMaximumWidth(60)
            lay = QLineEdit()
            col = QComboBox()
            for n, (nm, _) in PALETTE.items():
                col.addItem(_swatch(n), nm, n)
            typ = QComboBox(); typ.addItems(LINETYPES)
            wt = QComboBox()
            for w in LINEWEIGHTS:
                wt.addItem("Default" if w == 0 else f"{w:.2f} mm", w)
            num = QCheckBox()
            sz = QLineEdit(); sz.setMaximumWidth(110); sz.setPlaceholderText("any text")
            un = QComboBox(); un.addItems(UNITS); un.setMaximumWidth(80)
            wty = QComboBox(); wty.setEditable(True); wty.setMaximumWidth(120)
            wty.addItems(self.wire_types); wty.setCurrentText("")
            ssz, sty = QCheckBox(), QCheckBox()
            ssz.setToolTip("Print the size under the wire"); sty.setToolTip("Print the type under the wire")
            for c, w in enumerate((rl, lab, lay, col, typ, wt, num, sz, un, wty, ssz, sty)):
                grid.addWidget(w, i + 1, c)
            for lst, w in zip((self.rowlabels, self.labels, self.lays, self.colors, self.types, self.weights,
                               self.nums, self.sizes, self.units, self.wtypes, self.show_sz, self.show_ty),
                              (rl, lab, lay, col, typ, wt, num, sz, un, wty, ssz, sty)):
                lst.append(w)
        autoname = QPushButton("Name layers from the set name")
        autoname.setToolTip('e.g. set "480 VAC" + label L1 -> layer "480 VAC L1"')
        autoname.clicked.connect(self.on_autoname)
        forget = QPushButton("Remove a wire type from the list...")
        forget.clicked.connect(self.on_forget_type)
        note = QLabel("The wire layers are made and kept up to date here (they are not in the Layers dialog). "
                      "Quantity applies to the AC schemes; a DC scheme draws one wire. Renaming a layer renames it "
                      "everywhere in the drawing.")
        note.setWordWrap(True)
        right = QVBoxLayout(); right.addLayout(form); right.addLayout(grid)
        right.addWidget(autoname); right.addWidget(forget); right.addWidget(note); right.addStretch()

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        top = QHBoxLayout(); top.addLayout(left, 1); top.addLayout(right, 3)
        root = QVBoxLayout(self); root.addLayout(top); root.addWidget(bb)

        self.count.valueChanged.connect(self._enable_rows)
        self.scheme.currentIndexChanged.connect(self._scheme_changed)
        self.list.currentRowChanged.connect(self._row_changed)
        self._refill()

    # ---------------------------------------------------------------- scheme combo
    def _fill_schemes(self, current):
        items = [(l, p) for l, p in PRESETS] + [(f"{k}   {v}", v) for k, v in self.schemes.items()]
        if current and all(p != current for _, p in items):
            items.append((f"Custom   {current}", current))
        self.scheme.blockSignals(True)
        self.scheme.clear()
        self.items = items
        for label, _ in items:
            self.scheme.addItem(label)
        self.scheme.addItem("New...")
        idx = next((k for k, (_, p) in enumerate(items) if p == current), 0)
        self.scheme.setCurrentIndex(idx)
        self.scheme.blockSignals(False)
        self._prev = idx
        self.pattern.setText(items[idx][1])

    def _scheme_changed(self, idx):
        if self._loading:
            return
        if idx == len(self.items):                                   # "New..."
            dlg = SchemeDialog(self, self.rules, set(self.schemes) | {l.split()[0] for l, _ in PRESETS})
            if dlg.exec():
                name, pat = dlg.result_scheme()
                self.schemes[name] = pat
                self._fill_schemes(pat)
            else:
                self.scheme.blockSignals(True); self.scheme.setCurrentIndex(self._prev); self.scheme.blockSignals(False)
        else:
            self._prev = idx
            self.pattern.setText(self.items[idx][1])
        if not wires.has_quantity(self.pattern.text()):
            self.count.setValue(1)
        self._enable_rows(self.count.value())

    def _enable_rows(self, n):
        multi = wires.has_quantity(self.pattern.text())
        self.count.setEnabled(multi)
        for w in (self.count, self.count_row_label):
            w.setVisible(multi)
        for w in (self.spacing, self.spacing_row_label):
            w.setVisible(multi and n > 1)
        for i in range(MAXW):
            on = i < n
            for w in (self.labels[i], self.lays[i], self.colors[i], self.types[i], self.weights[i], self.nums[i],
                      self.rowlabels[i], self.sizes[i], self.units[i], self.wtypes[i], self.show_sz[i],
                      self.show_ty[i]):
                w.setEnabled(on)
                w.setVisible(on)

    # ---------------------------------------------------------------- list <-> form
    def _refill(self, select=0):
        self._loading = True
        self.list.clear()
        self.list.addItems([p.name for p in self.entries])
        self._loading = False
        self._row = -1
        self.list.setCurrentRow(min(select, len(self.entries) - 1))

    def _wire_attrs(self, p, orig, i):
        """What to show for wire i: the real layer when it exists (it is the truth), else the set's values."""
        lay = self.layers_now.get(orig[i]) if i < len(orig) else None
        if lay is not None:
            return (lay.color, lay.linetype, lay.lineweight, lay.numbered, lay.wire_size, lay.size_unit, lay.wire_type,
                    lay.show_size, lay.show_type)
        return (p.colors[i], p.linetypes[i], p.weights[i], p.numbered[i], p.sizes[i], p.size_units[i], p.types[i],
                p.show_sizes[i], p.show_types[i])

    def _row_changed(self, row):
        if self._loading:
            return
        if not self._commit():
            self._loading = True; self.list.setCurrentRow(self._row); self._loading = False
            return
        self._row = row
        if not 0 <= row < len(self.entries):
            return
        p, orig = self.entries[row], self.origs[row]
        self._loading = True
        self.name.setText(p.name)
        first = self.layers_now.get(orig[0]) if orig else None
        self._fill_schemes((first.scheme if first is not None and first.scheme else p.scheme) or wires.AC_SETS)
        self.count.setValue(len(p.layers))
        self.spacing.setValue(p.spacing)
        for i in range(MAXW):
            has = i < len(p.layers)
            self.labels[i].setText(p.labels[i] if has else "")
            self.lays[i].setText(p.layers[i] if has else "")
            col, typ, wt, num, sz, un, wty, ssz, sty = (self._wire_attrs(p, orig, i) if has else
                                                        (7, "continuous", 0.0, True, "", "", "", False, False))
            self.colors[i].setCurrentIndex(max(0, self.colors[i].findData(col)))
            self.types[i].setCurrentText(typ if typ in LINETYPES else "continuous")
            wi = self.weights[i].findData(wt)
            if wi < 0:
                self.weights[i].addItem(f"{wt:.2f} mm", wt); wi = self.weights[i].count() - 1
            self.weights[i].setCurrentIndex(wi)
            self.nums[i].setChecked(bool(num))
            self.sizes[i].setText(sz)
            self.units[i].setCurrentIndex(max(0, self.units[i].findText(un)))
            self.wtypes[i].setCurrentText(wty)
            self.show_sz[i].setChecked(bool(ssz)); self.show_ty[i].setChecked(bool(sty))
        self._loading = False
        self._enable_rows(len(p.layers))

    def _commit(self):
        r = self._row
        if not 0 <= r < len(self.entries):
            return True
        name = self.name.text().strip()
        if not name:
            QMessageBox.warning(self, "Wires", "A wire set needs a name."); return False
        if any(i != r and p.name == name for i, p in enumerate(self.entries)):
            QMessageBox.warning(self, "Wires", f"There is already a wire set named {name}."); return False
        pat = self.pattern.text().strip() or wires.AC_SETS
        n = self.count.value() if wires.has_quantity(pat) else 1
        labels = [self.labels[i].text().strip() for i in range(n)]
        names = [self.lays[i].text().strip() for i in range(n)]
        if not all(labels) or not all(names):
            QMessageBox.warning(self, "Wires", "Every wire needs a label and a layer name."); return False
        if len(set(names)) != n:
            QMessageBox.warning(self, "Wires", "Each wire needs its own layer."); return False
        mine = {self.origs[r][i] for i in range(len(self.origs[r]))}
        graphics = {k for k, l in self.layers_now.items() if l.kind != "wire"}
        for nm in names:
            if nm in graphics and nm not in mine:
                QMessageBox.warning(self, "Wires", f"The layer name {nm} is already used by a drawing layer "
                                                   "(see Layers...)."); return False
        orig = [self.origs[r][i] if i < len(self.origs[r]) else names[i] for i in range(n)]
        self.entries[r] = m.MultilinePreset(
            name, names, self.spacing.value() if n > 1 else 0.0, [int(self.colors[i].currentData()) for i in range(n)],
            labels, pat, [self.types[i].currentText() for i in range(n)],
            [float(self.weights[i].currentData()) for i in range(n)], [self.nums[i].isChecked() for i in range(n)],
            [self.sizes[i].text().strip() for i in range(n)], [self.units[i].currentText() for i in range(n)],
            [self.wtypes[i].currentText().strip() for i in range(n)], [self.show_sz[i].isChecked() for i in range(n)],
            [self.show_ty[i].isChecked() for i in range(n)])
        self.origs[r] = orig
        me = self.entries[r]
        for i, p in enumerate(self.entries):                 # sets may share a layer: keep its look the same
            if i == r:
                continue
            for j, nm in enumerate(p.layers):
                if nm in me.layers:
                    k = me.layers.index(nm)
                    for a in ("colors", "linetypes", "weights", "numbered", "sizes", "size_units", "types",
                              "show_sizes", "show_types"):
                        getattr(p, a)[j] = getattr(me, a)[k]
        item = self.list.item(r)
        if item is not None:
            item.setText(name)
        return True

    def on_forget_type(self):
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getItem(self, "Wire types", "Remove from the list (used wires keep their text):",
                                        wiretypes.load(), 0, False)
        if ok and name:
            wiretypes.remove(name)
            self.wire_types = wiretypes.load()
            for cb in self.wtypes:
                cur = cb.currentText()
                cb.clear(); cb.addItems(self.wire_types); cb.setCurrentText(cur)

    def on_autoname(self):
        name = self.name.text().strip()
        for i in range(self.count.value()):
            self.lays[i].setText(f"{name} {self.labels[i].text().strip()}".strip())

    def on_add(self):
        if not self._commit():
            return
        names = {p.name for p in self.entries}
        taken = {x for p in self.entries for x in p.layers} | set(self.layers_now)
        n = 1
        while f"Wires {n}" in names or any(f"Wires {n} {lb}" in taken for lb in ("L1", "L2", "L3")):
            n += 1
        nm = f"Wires {n}"
        self.entries.append(m.MultilinePreset(nm, [f"{nm} L1", f"{nm} L2", f"{nm} L3"], 0.0, [7, 1, 5],
                                              ["L1", "L2", "L3"], wires.AC_SETS))
        self.origs.append([f"{nm} L1", f"{nm} L2", f"{nm} L3"])
        self._refill(len(self.entries) - 1)

    def on_delete(self):
        r = self.list.currentRow()
        if r < 0 or len(self.entries) <= 1:
            return
        used = [x for x in self.origs[r] if x in self.used_layers]
        if used:
            QMessageBox.information(self, "Wires", "Drawing objects are on " + ", ".join(used) + ". The set is "
                                    "removed but those layers stay (as one-wire sets) until they are empty.")
        del self.entries[r], self.origs[r]
        self._row = -1
        self._refill(max(0, r - 1))

    def accept(self):
        if self._commit():
            wiretypes.add([t for p in self.entries for t in p.types])      # a typed new type joins the list
            super().accept()

    def result_presets(self):
        return OrderedDict((p.name, p) for p in self.entries)

    def result_schemes(self):
        return dict(self.schemes)

    def result_renames(self):
        """{old layer name: new} for wires whose layer was renamed."""
        out = {}
        for p, orig in zip(self.entries, self.origs):
            for o, n in zip(orig, p.layers):
                if o != n and o in self.layers_now:
                    out[o] = n
        return out


PresetDialog = WiresDialog          # the old name

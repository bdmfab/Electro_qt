"""Electro_qt main window: one tab per sheet, shared toolbars."""
from __future__ import annotations
import os
import sys
from PySide6.QtCore import Qt, QSettings
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QColor, QPixmap, QIcon, QUndoGroup
from PySide6.QtWidgets import (QApplication, QMainWindow, QToolBar, QComboBox, QLabel, QTabWidget,
                               QFileDialog, QMessageBox, QInputDialog, QColorDialog,
                               QFontComboBox, QDoubleSpinBox, QDockWidget)
from .. import model as m
from .. import save_project, load_project, fields
from ..geometry import walk
from ..templates import default_templates, sheet_from_template
from .scene import EditorScene, DEFAULT_BG
from .commands import LayerStateCmd
from .layers import LayerDialog
from .presets import WiresDialog
from .titledlg import TitleBlockDialog
from .textdlg import fill_color_combo
from .view import EditorView
from .properties import PropertiesPanel
from .library import LibraryPanel
from .blockdlg import CopyBlockDialog
from .. import blocks as bk
from .. import numbering as nb
from ..prof import timed
from .commands import EditCmd
from .. import xmlio
from .. import errlog
from .. import __version__
from .tools import TOOLS
from .items import aci_color
from .hooksui import HooksMixin
from .updateui import UpdateMixin

# toolbar / panel widths (pixels): change these to taste
LAYER_BOX_W = 210        # layer drop-down
STANDARDS_BOX_W = 120    # colour standard drop-down
STYLES_BOX_W = 85        # text style drop-down

TOOL_KEYS = {"select": "V", "line": "L", "rect": "R", "circle": "C", "arc": "A", "dot": "D", "text": "T",
             "trim": "X", "fillet": "F", "chamfer": "H", "wires": "W", "cloud": "K", "bomitem": "B", "slot": "S"}

TOOL_LABELS = {"bomitem": "BOM item"}


def default_project() -> m.Project:
    p = m.Project("Untitled")
    p.layers["0"] = m.Layer("0", 7, "graphics")      # everything else is user-made (Layers...)
    p.templates.update(default_templates())
    p.info["date"] = fields.today()
    first = next(iter(p.templates.values()))
    p.add_sheet(sheet_from_template(first, 1, "Sheet 1"))
    return p


class MainWindow(HooksMixin, UpdateMixin, QMainWindow):
    def __init__(self, project=None, path=None, progress=None):
        super().__init__()
        step = progress or (lambda *a, **k: None)
        self.path = path
        self.project = project or default_project()
        from ..libstore import LibraryStore
        step("Reading the block library...")
        self.store = LibraryStore(self._library_root())
        self._init_hooks()
        self.bg_color = DEFAULT_BG
        self._extra_dirty = False                  # changes that are not on an undo stack
        self.undo_group = QUndoGroup(self)
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.props = PropertiesPanel(self)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.props)
        self.lib = LibraryPanel(self)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.lib)
        from .paneldlg import PartsPanel
        self.parts = PartsPanel(self)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.parts)
        self.parts.place.connect(self.on_place_panel_part)
        self.lib.place.connect(self.on_place_block)
        self.lib.edit.connect(self.on_edit_block)
        self.lib.edit_geometry.connect(self.on_edit_block_geometry)
        self.lib.delete.connect(self.on_delete_block)
        self.lib.copy.connect(self.on_copy_block)
        self.lib.save_to_library.connect(self.on_save_to_library)
        self.lib.reload.connect(self.on_reload_library)
        self.lib.choose_root.connect(self.on_choose_library)
        self.lib.edit_files.connect(self.on_edit_library)
        self.lib.new_folder.connect(self.on_new_folder)
        self.lib.rename_folder.connect(self.on_rename_folder)
        self.lib.delete_folder.connect(self.on_delete_folder)
        self.lib.import_lib.connect(self.on_import_library)
        self.lib.export_lib.connect(self.on_export_library)
        self.coord = QLabel("")
        self.statusBar().addPermanentWidget(self.coord)
        from PySide6.QtCore import QTimer
        self._later_refresh = QTimer(self)               # cross-references and the panel parts list follow an edit
        self._later_refresh.setSingleShot(True)          # a moment later, so drawing a chain of wires is not held up
        self._later_refresh.setInterval(250)
        self._later_refresh.timeout.connect(self._refresh_after_edit)
        self._build_ui()
        pages = sorted(self.project.sheets)
        for n, pg in enumerate(pages):
            step(f"Drawing sheet {pg:02d}  ({n + 1} of {len(pages)})...", n, len(pages))
            self._add_tab(self.project.sheets[pg])
        step("Finishing...", len(pages), len(pages))
        for key in self._reference_keys():                      # reference PDFs stored in the project
            self._open_ref_tab(key, select=False)
        self.tabs.setTabsClosable(True)              # only block-editing tabs keep their close button
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self._tab_buttons()
        self.tabs.currentChanged.connect(self._tab_changed)
        self._tab_changed(self.tabs.currentIndex())
        self._title()
        self.resize(1300, 880)

    # ------------------------------------------------------------ current tab
    @property
    def view(self):
        return self.tabs.currentWidget()

    @property
    def scene_(self):
        v = self.tabs.currentWidget()
        return v.scene() if v is not None else None

    @timed("main.refresh_after_edit")
    def _refresh_after_edit(self):
        self._refresh_xrefs()
        self._refresh_parts()

    def _refresh_xrefs(self):
        for sc in self._sheet_scenes():
            sc.refresh_xrefs()

    def on_add_connector_block(self):
        import copy
        added = []
        for kind in ("from", "to"):
            blk = bk.default_connector_block(kind)
            if blk.name in self.store.blocks or blk.name in self.project.blocks:
                if QMessageBox.question(self, "Connector blocks", f"'{blk.name}' already exists. Replace it with the current "
                                        "default (placed ones keep their names and update)?") != QMessageBox.StandardButton.Yes:
                    continue
            self.project.blocks[blk.name] = copy.deepcopy(blk)
            try:
                self.store.new_folder(blk.folder)
                self.store.save_block(blk)
            except OSError as ex:
                QMessageBox.warning(self, "Library", f"Could not write the library file:\n{ex}"); return
            added.append(blk.name)
        self._dirty_library()
        if added:
            self._refresh_all()
        self.statusBar().showMessage(
            ("Added " + " and ".join(added) + " to the library folder GOTO. Place From / To at the ends of the wire "
             "on each sheet, giving both the same name.") if added else "From and To are already in the library.", 10000)

    def _sheet_scenes(self):
        return [sc for sc in self._scenes() if not sc.block_edit]

    def _tab_buttons(self):
        from PySide6.QtWidgets import QTabBar
        bar = self.tabs.tabBar()
        self.tabs.setTabsClosable(False)             # re-create the buttons, then keep them on block tabs only
        self.tabs.setTabsClosable(True)
        for i in range(self.tabs.count()):
            if not self.tabs.widget(i).scene().block_edit:
                bar.setTabButton(i, QTabBar.ButtonPosition.RightSide, None)

    def _scenes(self):
        return [self.tabs.widget(i).scene() for i in range(self.tabs.count())]

    def _tab_label(self, sheet):
        from ..exportnames import tab_label
        return tab_label(sheet)

    def _add_tab(self, sheet, index=None):
        sc = EditorScene(self.project, sheet)
        v = EditorView(sc)
        self.undo_group.addStack(sc.undo)
        sc.status.connect(lambda s, sc=sc: self.coord.setText(s) if sc is self.scene_ else None)
        sc.prompt.connect(lambda s, sc=sc: self.statusBar().showMessage(s) if sc is self.scene_ else None)
        sc.tool_changed.connect(lambda n, sc=sc: self._follow_tool(sc, n))
        sc.layers_changed.connect(lambda sc=sc: self._layers_changed(sc))
        sc.blocks_changed.connect(lambda sc=sc: self._blocks_changed(sc))
        sc.block_made.connect(self._block_made)
        sc.edit_block_requested.connect(self.on_edit_block_geometry)
        sc.block_values_changed.connect(self._apply_block_values)
        sc.undo.indexChanged.connect(lambda _i: self._later_refresh.start())   # xrefs / parts list: after the click
        sc.panel_placed.connect(self._refresh_parts)
        sc.apply_goto = self.apply_goto
        sc.wire_props_changed = self._redraw_wire_labels
        sc.scene_for_page = lambda pg: next((x for x in self._sheet_scenes() if x.sheet.page == pg), None)
        sc.folder_choices = list(self.store.folders)
        sc.undo.cleanChanged.connect(self._title)
        i = self.tabs.addTab(v, self._tab_label(sheet)) if index is None else \
            self.tabs.insertTab(index, v, self._tab_label(sheet))
        self._tab_buttons()
        self._sync(sc)
        return i

    def _tab_changed(self, i):
        sc = self.scene_
        if sc is None:
            return
        self.undo_group.setActiveStack(sc.undo)
        self.props.attach(sc)
        self.panel_tb.setVisible(bool(sc.sheet.panel))
        self._refresh_parts()
        self._sync(sc)
        self._follow_tool(sc, sc.tool.name)
        self.statusBar().showMessage(sc.tool.hint())
        self.view.setFocus()

    def _sync(self, sc=None):
        """Toolbar state is the source of truth; push it into a scene."""
        sc = sc or self.scene_
        if sc is None:
            return
        s = sc.snap_settings
        s.ortho, s.grid = self.act_ortho.isChecked(), self.act_snap.isChecked()
        s.end = s.mid = s.center = s.quad = self.act_osnap.isChecked()
        sc.show_grid = self.act_grid.isChecked()
        sc.current_layer = self.layer_box.currentData() or "0"
        sc.preset_name = self.preset_box.currentData()
        if sc.bg.name() != QColor(self.bg_color).name():
            sc.set_background(self.bg_color)
        sc.update()

    def _title(self, *_):
        from .. import profiles
        profiles.set_folder(self.store.root)            # footprint profiles live in the block library folder
        profiles.adopt(os.path.dirname(os.path.abspath(self.path)) if self.path else "")
        dirty = self._extra_dirty or any(not sc.undo.isClean() for sc in self._scenes())
        self.setWindowTitle(f"Electro_qt - {self.path or 'unsaved'}{' *' if dirty else ''}")

    # ------------------------------------------------------------------ UI
    def _act(self, text, slot=None, shortcut=None, checkable=False, checked=False):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.setCheckable(checkable)
        if checkable:
            a.setChecked(checked)
        if slot:
            (a.toggled if checkable else a.triggered).connect(slot)
        return a

    def _on_scene(self, fn):
        """Slot that runs fn(scene) on the current sheet (ignores the 'checked' argument)."""
        return lambda _=False: fn(self.scene_) if self.scene_ is not None else None

    def _build_ui(self):
        S = QKeySequence.StandardKey
        fm = self.menuBar().addMenu("&File")
        fm.addAction(self._act("&New", self.on_new, S.New))
        fm.addAction(self._act("&Open...", self.on_open, S.Open))
        fm.addAction(self._act("Open &DXF (scratch tab)...", self.on_open_dxf))
        fm.addAction(self._act("Open &reference PDF (tab, kept in the project)...", self.on_open_reference_pdf))
        fm.addAction(self._act("&Save", self.on_save, S.Save))
        fm.addAction(self._act("Save &As...", self.on_save_as, S.SaveAs))
        fm.addSeparator()
        fm.addAction(self._act("BOM &addendum...", self.on_bom_addendum))
        ex = fm.addMenu("&Export")
        ex.addAction(self._act("&All (in order, as below)", self.on_export_all))
        ex.addSeparator()
        ex.addAction(self._act("&Wire list (CSV)...", lambda: self.on_export("wires")))
        ex.addAction(self._act("Wire &labels (CSV)...", lambda: self.on_export("labels")))
        ex.addAction(self._act("&Bill of materials (CSV)...", lambda: self.on_export("bom")))
        ex.addSeparator()
        ex.addAction(self._act("PDF - &all sheets (one per tab + job file)", lambda: self.on_export_pdf(True)))
        ex.addAction(self._act("PDF - this &sheet", lambda: self.on_export_pdf(False)))
        ex.addSeparator()
        ex.addAction(self._act("&DXF - all sheets (one file per tab)", lambda: self.on_export_dxf(True)))
        ex.addAction(self._act("DXF - &this sheet", lambda: self.on_export_dxf(False)))
        fm.addSeparator()
        fm.addAction(self._act("&Scripts...", self.on_scripts))
        fm.addAction(self._act("Error &log...", self.on_error_log))
        fm.addAction(self._act("Check for &updates...", self.on_check_updates))
        from PySide6.QtCore import QSettings
        fm.addAction(self._act("Check for updates at startup", self.on_toggle_update_check, checkable=True,
                               checked=str(QSettings("Electro_qt", "Electro_qt").value("updates/check", "true")).lower()
                               == "true"))
        fm.addAction(self._act("&Quit", self.close, S.Quit))

        em = self.menuBar().addMenu("&Edit")
        self.undo_act = self.undo_group.createUndoAction(self, "Undo")
        self.undo_act.setShortcut(S.Undo)
        self.redo_act = self.undo_group.createRedoAction(self, "Redo")
        self.redo_act.setShortcut(S.Redo)
        em.addAction(self.undo_act); em.addAction(self.redo_act)
        em.addSeparator()
        em.addAction(self._act("&Copy", self._on_scene(lambda s: s.copy_selected()), S.Copy))
        em.addAction(self._act("Cu&t", self._on_scene(lambda s: s.cut_selected()), S.Cut))
        em.addAction(self._act("&Paste", self._on_scene(lambda s: s.paste()), S.Paste))
        em.addAction(self._act("&Delete", self._on_scene(lambda s: s.delete_selected()), S.Delete))
        em.addAction(self._act("Select &all", self._on_scene(
            lambda s: [i.setSelected(True) for i in s.items() if hasattr(i, "entity_id") and i.parentItem() is None]),
            S.SelectAll))
        em.addAction(self._act("Make &block...", self._on_scene(lambda s: s.make_block_dialog()), "Ctrl+B"))
        em.addAction(self._act("E&xplode block", self._on_scene(lambda s: s.explode_blocks()), "Ctrl+Shift+X"))
        em.addAction(self._act("&Array...", self._on_scene(lambda s: s.array_dialog()), "Ctrl+Shift+A"))
        em.addSeparator()
        em.addAction(self._act("Rotate 90° counter-clockwise", self._on_scene(lambda s: s.rotate_selected(90)), "Ctrl+R"))
        em.addAction(self._act("Rotate 90° clockwise", self._on_scene(lambda s: s.rotate_selected(-90)), "Ctrl+Shift+R"))
        em.addAction(self._act("Mirror left-right", self._on_scene(lambda s: s.mirror_selected("v")), "Ctrl+M"))
        em.addAction(self._act("Mirror top-bottom", self._on_scene(lambda s: s.mirror_selected("h")), "Ctrl+Shift+M"))

        sm = self.menuBar().addMenu("&Sheet")
        sm.addAction(self._act("&Add sheet from template...", self.on_add_sheet))
        sm.addAction(self._act("&Delete this sheet...", self.on_delete_sheet))
        sm.addSeparator()
        sm.addAction(self._act("&Letter rules...", self.on_letter_rules))
        sm.addAction(self._act("Update &wire numbers", self.on_update_numbers, "F5"))
        sm.addAction(self._act("Update device &tags...", self.on_update_tags))
        sm.addAction(self._act("&Rule check...", self.on_rule_check))
        sm.addSeparator()
        sm.addAction(self._act("&Title block...", self.on_title_block))
        sm.addAction(self._act("Sheet t&ype (1 / 2 columns)...", self.on_sheet_type))
        sm.addAction(self._act("&Move sheet...", self.on_move_sheet))
        sm.addAction(self._act("&Renumber sheets", self.on_renumber_sheets))
        sm.addAction(self._act("Add &cover sheet", self.on_add_cover))
        sm.addAction(self._act("Cover sheet i&mage...", self.on_cover_image))
        sm.addAction(self._act("Remove cover sheet image", self.on_remove_cover_image))
        sm.addAction(self._act("Title block &image...", self.on_logo))
        sm.addAction(self._act("&Remove title block image", self.on_remove_logo))

        pm = self.menuBar().addMenu("&Panel")
        self._panel_acts = []                      # the same actions fill the Panel toolbar (shown on panel sheets)
        for item in (("&New panel layout...", self.on_new_panel), None,
                           ("Insert &DIN rail...", lambda: self.on_insert_run("rail")),
                           ("Insert wire d&uct...", lambda: self.on_insert_run("duct")),
                           ("Place a &part...", lambda: (self.parts.show(), self.parts.raise_())),
                           ("Add &terminal blocks...", self.on_add_terminals),
                           ("&Ungroup terminal blocks", self._on_scene(lambda s: s.ungroup_terminals())), None,
                           ("Di&mension", self.on_dimension),
                           ("&Size of selected...", self.on_panel_size),
                           ("&Spacing between objects...", self.on_panel_gap),
                           ("Dimension &units (in / mm)...", self.on_panel_units),
                           ("Dimension &text height...", self._on_scene(lambda s: s.dim_text_height())),
                           ("&Check layout", self.on_panel_check)):
            if item is None:
                pm.addSeparator(); self._panel_acts.append(None)
            else:
                act = self._act(*item)
                pm.addAction(act); self._panel_acts.append(act)

        vm = self.menuBar().addMenu("&View")
        vm.addAction(self._act("Zoom &extents", lambda _=False: self.view.zoom_extents(), "Home"))
        vm.addAction(self._act("Grid &divisions...", self.on_grid_divisions))
        lm = self.menuBar().addMenu("&Library")
        lm.addAction(self._act("Add off-page &connector block", self.on_add_connector_block))
        lm.addAction(self._act("Close &block edit tab", lambda: self._close_tab(self.tabs.currentIndex())))
        lm.addAction(self._act("&Apply block edit", lambda: self.on_apply_block_edit(), "Ctrl+Shift+B"))
        lm.addAction(self._act("&Update project blocks from library...", self.on_update_from_library))
        lm.addAction(self._act("&Reload library", self.on_reload_library))
        lm.addAction(self._act("&Header styles...", self.on_header_styles))
        lm.addAction(self._act("&Profiles...", self.on_profiles))
        lm.addSeparator()
        lm.addAction(self._act("Library &folder...", self.on_choose_library))
        lm.addAction(self._act("Use the &default library folder", self.on_default_library))

        vm.addAction(self.props.toggleViewAction())
        vm.addAction(self.parts.toggleViewAction())
        vm.addAction(self.lib.toggleViewAction())
        bm = vm.addMenu("&Background")
        for label, col in (("Dark", DEFAULT_BG), ("Black", "#000000"), ("Gray", "#6b6f76"),
                           ("Light", "#d9dbe0"), ("White", "#ffffff")):
            bm.addAction(self._act(label, lambda _=False, c=col: self._set_bg(c)))
        bm.addAction(self._act("Custom...", self.on_custom_bg))

        hm = self.menuBar().addMenu("&Help")
        hm.addAction(self._act("&User manual (PDF)", self.on_manual, "F1"))
        hm.addAction(self._act("&About Electro_qt", self.on_about))

        # ---- first toolbar: tools and snaps
        tb = QToolBar("Tools"); tb.setMovable(False)
        self.addToolBar(tb)
        grp = QActionGroup(self); grp.setExclusive(True)
        self.tool_actions = {}
        for name in TOOLS:
            if name not in TOOL_KEYS:          # resize / paste: started from menus, not the toolbar
                continue
            a = self._act(f"{TOOL_LABELS.get(name, name.capitalize())} ({TOOL_KEYS[name]})", None, TOOL_KEYS[name], True, name == "select")
            a.toggled.connect(lambda on, n=name: on and self.scene_ is not None
                              and self.scene_.tool.name != n and self.scene_.request_tool(n))
            grp.addAction(a); tb.addAction(a); self.tool_actions[name] = a
        tb.addSeparator()
        self.panel_tb = QToolBar("Panel"); self.panel_tb.setMovable(False)       # right of the tools, panel sheets only
        self.addToolBar(self.panel_tb)
        for act in self._panel_acts:
            if act is None:
                self.panel_tb.addSeparator()
            else:
                self.panel_tb.addAction(act)
        self.panel_tb.setVisible(False)
        self.act_ortho = self._act("Ortho (F8)", lambda _on: self._sync(), "F8", True, True)
        self.act_snap = self._act("Snap grid (F9)", lambda _on: self._sync(), "F9", True, True)
        self.act_osnap = self._act("Object snap (F3)", lambda _on: self._sync(), "F3", True, True)
        self.act_grid = self._act("Grid (F7)", lambda _on: self._sync(), "F7", True, True)
        from PySide6.QtWidgets import QToolButton
        for a in (self.act_ortho, self.act_snap, self.act_osnap, self.act_grid):
            btn = QToolButton(); btn.setDefaultAction(a); btn.setAutoRaise(True)       # next to the X Y readout
            self.statusBar().addPermanentWidget(btn)

        # ---- second toolbar row: layer, colour standard, text
        tb2 = QToolBar("Properties"); tb2.setMovable(False)
        self.addToolBarBreak()
        self.addToolBar(tb2)
        tb2.addAction(self._act("Layers...", self.on_layers, "Ctrl+L"))
        self.layer_box = QComboBox(); self.layer_box.setToolTip("Layer new objects are drawn on")
        self.layer_box.setMinimumWidth(LAYER_BOX_W)
        self.layer_box.currentIndexChanged.connect(self._ui_changed)
        tb2.addWidget(self.layer_box)
        tb2.addSeparator()

        tb2.addAction(self._act("Wires...", self.on_wires))
        self.preset_box = QComboBox(); self.preset_box.setToolTip("Wire set the Wires tool (W) draws")
        self.preset_box.setMinimumWidth(STANDARDS_BOX_W)
        self.preset_box.setMaximumWidth(STANDARDS_BOX_W)
        self.preset_box.currentIndexChanged.connect(self._ui_changed)
        tb2.addWidget(self.preset_box)
        tb2.addSeparator()


        self.refresh_layers()
        self.refresh_presets()
        self._refresh_library()
        try:
            saved = QSettings("Electro_qt", "Electro_qt").value("background")
            if saved:
                self.bg_color = str(saved)
        except Exception:        # noqa: BLE001 - settings are a convenience only
            pass

    def _ui_changed(self, *_):
        self._sync()
        if self.view is not None:
            self.view.setFocus()

    def _follow_tool(self, sc, name):
        if sc is not self.scene_:
            return
        a = self.tool_actions.get(name)
        if a is not None and not a.isChecked():
            # Not blockSignals: the action group un-ticks the previous tool through the action's own signals, so
            # blocking them left the old tool and Select both highlighted. The toggled handler already ignores
            # a tool that is current, so there is no loop.
            a.setChecked(True)

    def _layers_changed(self, origin):
        for sc in self._scenes():
            if sc is not origin:
                sc.rebuild()
        self.refresh_layers()

    # ------------------------------------------------------------ appearance
    def _set_bg(self, color, remember=True):
        self.bg_color = str(color)
        for sc in self._scenes():
            sc.set_background(self.bg_color)
        self.refresh_layers()
        if remember:
            try:
                QSettings("Electro_qt", "Electro_qt").setValue("background", self.bg_color)
            except Exception:    # noqa: BLE001
                pass

    def on_manual(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from .. import paths
        p = paths.manual_path()
        if p is None:
            QMessageBox.information(self, "User manual", "The manual (docs/Electro_qt_Manual.pdf) was not found "
                                    "next to the program.")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(p))):
            QMessageBox.information(self, "User manual", f"Could not open the PDF viewer. The file is:\n{p}")

    def on_about(self):
        QMessageBox.about(self, "About Electro_qt",
                          f"<b>Electro_qt</b><br>Version {__version__}<br>"
                          "2D CAD for industrial electrical schematics")

    def on_custom_bg(self):
        c = QColorDialog.getColor(QColor(self.bg_color), self, "Background color")
        if c.isValid():
            self._set_bg(c.name())

    # ------------------------------------------------------------ layers / standards
    def refresh_layers(self):
        cur = self.layer_box.currentData()
        self.layer_box.blockSignals(True)
        self.layer_box.clear()
        for name, lay in self.project.layers.items():
            pm = QPixmap(14, 14); pm.fill(aci_color(lay.color))
            self.layer_box.addItem(QIcon(pm), name + ("  (wire)" if lay.kind == "wire" else ""), name)
        self.layer_box.setCurrentIndex(max(0, self.layer_box.findData(cur)))
        self.layer_box.blockSignals(False)
        self._sync()

    def refresh_presets(self):
        cur = self.preset_box.currentData()
        self.preset_box.blockSignals(True)
        self.preset_box.clear()
        for name, p in self.project.multiline_presets.items():
            self.preset_box.addItem(f"{name}", name)
        self.preset_box.setCurrentIndex(max(0, self.preset_box.findData(cur)))
        self.preset_box.blockSignals(False)
        self._sync()

    def on_layers(self):
        sc = self.scene_
        used = {e.style.layer for s in self.project.sheets.values() for e in walk(s.entities)}
        dlg = LayerDialog(self, self.project.layers, used)
        if not dlg.exec():
            return
        new_layers, renames = dlg.result_layers()
        for k, lay in self.project.layers.items():           # wire layers are the Wires dialog's
            if lay.kind == "wire":
                new_layers[k] = lay
        before = sc.capture_layer_state()
        self.project.layers.clear()
        self.project.layers.update(new_layers)
        for s in self.project.sheets.values():
            for e in walk(s.entities):
                e.style.layer = renames.get(e.style.layer, e.style.layer)
                if isinstance(e, m.Line):
                    if sc.is_numbered_wire(e.style.layer):
                        e.number = e.number or m.WireNumber("auto", "")
                    else:
                        e.number = None
        for s2 in self._scenes():
            s2.current_layer = renames.get(s2.current_layer, s2.current_layer)
        after = sc.capture_layer_state()
        sc.undo.push(LayerStateCmd(sc, before, after))
        self.view.setFocus()

    def on_profiles(self):
        """Profile families: part-number lists, link and footprint (the .electro_profiles.ini file)."""
        from .profiledlg import ProfilesDialog
        from .. import profiles
        dlg = ProfilesDialog(self, list(self.project.blocks))
        if dlg.exec():
            if not profiles.write_all(dlg.result_profiles()):
                QMessageBox.warning(self, "Profiles", "The profiles file could not be written.")
            self._refresh_all()

    def on_header_styles(self):
        """Header styles: how a part's label text looks. Parts name one in Part properties."""
        from .headerdlg import HeaderStylesDialog
        used = {b.header for b in self.project.blocks.values() if b.header}
        dlg = HeaderStylesDialog(self, self.project.header_styles, used)
        if not dlg.exec():
            return
        self.project.header_styles = dict(dlg.result_styles())
        ren = dlg.result_renames()
        if ren:                                    # parts / library blocks follow a renamed style
            for blk in self.project.blocks.values():
                if blk.header in ren:
                    blk.header = ren[blk.header]
            for blk in list(self.store.blocks.values()):
                if blk.header in ren:
                    blk.header = ren[blk.header]
                    try:
                        self.store.save_block(blk)
                    except OSError:
                        pass
        self._refresh_all()
        for sc in self._scenes():                  # earlier undo steps would restore stale label looks
            sc.undo.clear()
        self._extra_dirty = True
        self._title()
        self.view.setFocus()

    # ------------------------------------------------------------ blocks / shared library
    def _library_root(self):
        try:
            v = QSettings("Electro_qt", "Electro_qt").value("library_root")
            if v:
                return str(v)
        except Exception:        # noqa: BLE001 - settings are a convenience only
            pass
        return None              # -> the 'blocks' folder next to run_electro.py

    def _blocks_changed(self, origin):
        for sc in self._scenes():
            if sc is not origin:
                sc.rebuild()
        self._refresh_library()
        self.props.refresh()

    def _refresh_library(self):
        st = self.store
        for sc in self._scenes():
            sc.folder_choices = list(st.folders)
        self.lib.refresh(st.blocks, st.folders,
                         [n for n in sorted(self.project.blocks) if n not in st.blocks], str(st.root))

    def _dirty_library(self):
        self._refresh_library()
        self._extra_dirty = True
        self._title()

    def _block_made(self, blk):
        """A block was just made from a selection: keep a copy in the shared library."""
        import copy
        try:
            self.store.save_block(copy.deepcopy(blk))
        except OSError as ex:
            QMessageBox.warning(self, "Library", f"The block is in this project but could not be saved "
                                                  f"to the shared library:\n{ex}")
        self._refresh_library()

    def _find_block(self, name):
        return self.store.blocks.get(name) or self.project.blocks.get(name)

    def on_place_block(self, name):
        import copy
        sc = self.scene_
        if sc is None:
            return
        if name not in self.project.blocks:              # first use in this project: copy it in
            src = self.store.blocks.get(name)
            if src is None:
                return
            self.project.blocks[name] = copy.deepcopy(src)
            self._refresh_library()
            self._extra_dirty = True
            self._title()
        sc.place_block_name = name
        sc.request_tool("place")
        self.view.setFocus()

    def on_edit_block(self, name):
        import copy
        blk = self._find_block(name)
        if blk is None:
            return
        from .partprops import PartPropertiesDialog
        dlg = PartPropertiesDialog(self, self.project, blk, None, folders=self.store.folders,
                                   rules=self.project.prefix_rules)
        if not dlg.exec():
            return
        self._apply_block_values(name, dlg.values())
        if dlg.geometry_requested:
            self.on_edit_block_geometry(name)

    def _apply_block_values(self, name, v):
        """Block-level values from Part properties (all copies); saved to the library when the block lives there."""
        import copy
        blk = self._find_block(name)
        if blk is None:
            return
        keys = ("description", "part_number", "manufacturer", "hyperlink", "tag_prefix", "poles", "increment",
                "prefix_rule", "connector", "exclude_bom", "fp_w", "fp_h", "fp_d", "mount", "rail_cl")
        same = all(getattr(blk, k) == v[k] for k in keys if k in v) \
            and ("labels" not in v or (tuple(bk.label_lines_of(blk)) == tuple(v["labels"]) and blk.label_pos == v["label_pos"]
                                       and blk.header == v.get("header", blk.header))) \
            and ("folder" not in v or name not in self.store.blocks or blk.folder == v["folder"])
        if same:
            return
        for k in ("description", "part_number", "manufacturer", "hyperlink", "tag_prefix", "poles", "increment",
                  "prefix_rule", "connector", "exclude_bom", "fp_w", "fp_h", "fp_d", "mount", "rail_cl"):
            if k in v:
                setattr(blk, k, v[k])
        if "labels" in v:
            bk.rebuild_label(blk, v["labels"], v["label_pos"], v.get("header"))
        if name in self.store.blocks:
            blk.folder = v["folder"]
            try:
                self.store.save_block(blk)
            except OSError as ex:
                QMessageBox.warning(self, "Library", f"Could not write the library file:\n{ex}")
            if name in self.project.blocks:              # this project's copy follows
                self.project.blocks[name] = copy.deepcopy(blk)
        self._refresh_block_users(name)
        self._dirty_library()

    def _refresh_block_users(self, name):
        """Redraw only the sheets that place block `name` (a full rebuild of every sheet is slow on a big job)."""
        from .. import fields
        from ..geometry import walk
        fields.refresh_project(self.project)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for sc in self._scenes():
                if sc.sheet.panel or any(isinstance(e, m.BlockRef) and e.block == name
                                         for e in walk(sc.sheet.entities)):
                    sc.rebuild()
        finally:
            QApplication.restoreOverrideCursor()

    # ------------------------------------------------------------ edit a block's geometry
    def on_edit_block_geometry(self, name):
        blk = self._find_block(name)
        if blk is None:
            return
        for i in range(self.tabs.count()):
            sc = self.tabs.widget(i).scene()
            if sc.block_edit and sc.block_edit.get("name") == name:
                self.tabs.setCurrentIndex(i); return
        i = self._add_tab(bk.edit_sheet(blk))
        sc = self.tabs.widget(i).scene()
        sc.block_edit = {"name": name}
        sc.rebuild()
        self.tabs.setTabText(i, f"Block: {name}")
        self._tab_buttons()
        self.tabs.setCurrentIndex(i)
        self.tabs.widget(i).zoom_extents()
        self.statusBar().showMessage(f"Editing block {name}: draw / move / delete, add slots with the Slot tool "
                                     "(magenta cross = block origin). Library > Apply block edit saves it.", 12000)

    def on_open_dxf(self):
        """File > Open DXF: the drawing opens in a scratch tab (not part of the project). Use the normal tools
        there: select, copy with a base point into a sheet, or Make block from a selection. Blocks the DXF places
        come across as project blocks."""
        import copy
        from .. import dxfgeom
        path, _ = QFileDialog.getOpenFileName(self, "Open DXF", os.path.dirname(getattr(self, "path", "") or ""),
                                              "DXF (*.dxf)")
        if not path:
            return
        try:
            guess = dxfgeom.file_units(path)
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Open DXF", str(e)); return
        names = list(dxfgeom.UNITS)
        label = f"The file says: {guess}." if guess else "The file does not say what its units are."
        name, ok = QInputDialog.getItem(self, "Open DXF", f"{label}\nUnits of the drawing:", names,
                                        names.index(guess) if guess else 0, False)
        if not ok:
            return
        try:
            res = dxfgeom.import_geometry(path, dxfgeom.UNITS[name], existing_blocks=self.project.blocks,
                                          existing_layers=self.project.layers)
        except Exception as e:                           # noqa: BLE001 - a damaged file should not crash the program
            import traceback
            errlog.exception("Open DXF")
            box = QMessageBox(QMessageBox.Icon.Warning, "Open DXF", f"Could not read the DXF:\n{type(e).__name__}: {e}", parent=self)
            box.setDetailedText(traceback.format_exc()); box.exec(); return
        for ln, lay in res.layers.items():
            self.project.layers.setdefault(ln, lay)
        for bn, blk in res.blocks.items():
            bk.capture_layers(self.project, blk)
            self.project.blocks[bn] = copy.deepcopy(blk)
        base = os.path.basename(path)
        sheet = dxfgeom.scratch_sheet(res, f"DXF {base}")
        i = self._add_tab(sheet)
        sc = self.tabs.widget(i).scene()
        sc.block_edit = {"dxf": path}
        sc.rebuild()
        self.tabs.setTabText(i, f"DXF: {base}")
        self._tab_buttons()
        self.tabs.setCurrentIndex(i)
        self.tabs.widget(i).zoom_extents()
        if res.blocks:
            self._dirty_library()
        st = res.stats
        notes = [f"{k}: {v}" for k, v in st.items() if k.startswith(("skipped", "ellipses", "inserts"))]
        if res.renamed:
            notes += [f"block {a} renamed {b} (name taken)" for a, b in res.renamed.items()]
        msg = f"{st['objects']} object(s)" + (f", {st['blocks']} block(s) added to the project" if st["blocks"] else "")
        self.statusBar().showMessage(f"DXF opened: {msg}. Select, copy (with base point) into a sheet, or Make block.", 15000)
        if notes:
            QMessageBox.information(self, "Open DXF", f"{msg}.\n\nNot brought across as-is:\n  " + "\n  ".join(notes))

    # ------------------------------------------------------------ reference PDFs
    def _reference_keys(self):
        return sorted(k for k in self.project.assets if k.startswith("ref/") and k.lower().endswith(".pdf"))

    def _open_ref_tab(self, key, select=True):
        from . import pdftab
        base = key[len("ref/"):]
        i = self._add_tab(m.Sheet(0, base))                 # an empty drawing view under the viewer
        v = self.tabs.widget(i)
        v.scene().block_edit = {"pdf": key}
        self.tabs.setTabText(i, f"PDF: {base}")
        if not pdftab.attach(v, self.project.assets[key]):
            QMessageBox.information(self, "Reference PDF", "The PDF viewer is not installed here "
                                    "(pip install PySide6-Addons). The PDF is kept in the project and still goes into "
                                    "the PDF export.")
        self._tab_buttons()
        if select:
            self.tabs.setCurrentIndex(i)

    def on_open_reference_pdf(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Open reference PDF", "", "PDF (*.pdf)")
        for path in paths:
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError as ex:
                QMessageBox.warning(self, "Reference PDF", f"Could not read {path}:\n{ex}"); continue
            stem, ext = os.path.splitext(os.path.basename(path))
            key, n = f"ref/{stem}{ext}", 2
            while key in self.project.assets:
                key, n = f"ref/{stem} ({n}){ext}", n + 1
            self.project.assets[key] = data
            self._open_ref_tab(key)
            self._extra_dirty = True
        self._title()

    def on_apply_block_edit(self, sc=None):
        import copy
        sc = sc or self.scene_
        if sc is None or not sc.block_edit or "name" not in sc.block_edit:
            QMessageBox.information(self, "Apply block edit", "Open a block first (Library > right-click a block > Edit block)."); return False
        name = sc.block_edit["name"]
        old = self._find_block(name)
        if old is None:
            QMessageBox.warning(self, "Apply block edit", f"Block {name} no longer exists."); return False
        new = bk.block_from_sheet(old, sc.sheet)
        bk.capture_layers(self.project, new)
        if name in self.store.blocks:
            try:
                self.store.save_block(copy.deepcopy(new))
            except OSError as ex:
                QMessageBox.warning(self, "Library", f"Could not write the library file:\n{ex}")
        if name in self.project.blocks or name not in self.store.blocks:
            self.project.blocks[name] = copy.deepcopy(new)
        sc.undo.setClean()
        self._refresh_all()
        self._dirty_library()
        self.statusBar().showMessage(f"Block {name} updated ({len(new.slots)} slot(s)); placed copies follow", 8000)
        return True

    def _close_tab(self, i):
        sc = self.tabs.widget(i).scene()
        if not sc.block_edit:
            self.statusBar().showMessage("Only block-edit tabs can be closed.", 4000)
            return
        if "pdf" in sc.block_edit:                   # a reference PDF: closing removes it from the project
            key = sc.block_edit["pdf"]
            if QMessageBox.question(self, "Reference PDF", f"Remove {key[len('ref/'):]} from the project?\n"
                                    "It is deleted from the project file and no longer goes into the PDF export."
                                    ) != QMessageBox.StandardButton.Yes:
                return
            self.project.assets.pop(key, None)
            self._extra_dirty = True
            self.props.attach(None)
            self.undo_group.removeStack(sc.undo)
            self.tabs.removeTab(i)
            self._title()
            return
        if "dxf" in sc.block_edit:                   # a scratch tab: nothing to save back
            if not sc.undo.isClean() and QMessageBox.question(
                    self, "Close DXF tab", "This DXF tab is not saved anywhere (copy what you need into a sheet or make "
                    "a block first). Close it?") != QMessageBox.StandardButton.Yes:
                return
        elif not sc.undo.isClean():
            B = QMessageBox.StandardButton
            r = QMessageBox.question(self, "Block edit", f"Save the changes to block {sc.block_edit['name']}?",
                                     B.Save | B.Discard | B.Cancel)
            if r == B.Cancel or (r == B.Save and not self.on_apply_block_edit(sc)):
                return
        self.props.attach(None)
        self.undo_group.removeStack(sc.undo)
        self.tabs.removeTab(i)

    def on_delete_block(self, name):
        used = [pg for pg, sh in self.project.sheets.items()
                if any(isinstance(e, m.BlockRef) and e.block == name for e in walk(sh.entities))]
        if used:
            QMessageBox.information(self, "Delete block",
                                    f"'{name}' is placed on sheet(s) {', '.join(f'{p:02d}' for p in used)}. "
                                    "Delete those first.")
            return
        where = "the shared library" if name in self.store.blocks else "this project"
        if QMessageBox.question(self, "Delete block", f"Remove '{name}' from {where}?") \
                != QMessageBox.StandardButton.Yes:
            return
        if name in self.store.blocks:
            self.store.delete_block(name)
        self.project.blocks.pop(name, None)
        self._dirty_library()

    def on_copy_block(self, name):
        import copy
        src = self._find_block(name)
        if src is None:
            return
        dlg = CopyBlockDialog(self, name, self.store.folders, src.folder if name in self.store.blocks else "")
        if not dlg.exec():
            return
        new, folder = dlg.values()
        if not new or new in self.store.blocks or new in self.project.blocks:
            QMessageBox.warning(self, "Copy block", "Give the copy a name that is not already in use.")
            return
        b = copy.deepcopy(src)
        b.name, b.folder = new, folder
        for e in walk(b.entities):
            e.id = m.new_id()
        try:
            self.store.save_block(b)
        except OSError as ex:
            QMessageBox.warning(self, "Library", f"Could not write the library file:\n{ex}"); return
        self._dirty_library()

    def on_save_to_library(self, name):
        import copy
        blk = self.project.blocks.get(name)
        if blk is None or name in self.store.blocks:
            return
        folder, ok = QInputDialog.getItem(self, "Save to shared library", "Folder:",
                                          ["(top level)"] + self.store.folders, 0, False)
        if not ok:
            return
        b = copy.deepcopy(blk)
        b.folder = "" if folder == "(top level)" else folder
        try:
            self.store.save_block(b)
        except OSError as ex:
            QMessageBox.warning(self, "Library", f"Could not write the library file:\n{ex}"); return
        self._dirty_library()

    def on_update_from_library(self):
        """Replace this project's copies of blocks with the library's current versions."""
        import copy
        import xml.etree.ElementTree as ET

        def sig(b):
            c = copy.deepcopy(b); c.folder = ""
            return ET.tostring(xmlio.block_to_xml(c))
        diff = [n for n in self.project.blocks if n in self.store.blocks
                and sig(self.project.blocks[n]) != sig(self.store.blocks[n])]
        if not diff:
            QMessageBox.information(self, "Update from library", "This project's blocks already match the library.")
            return
        r = QMessageBox.question(self, "Update from library",
                                 "Replace this project's copy of these blocks with the library version? "
                                 "Placed parts change to match.\n\n" + "\n".join(sorted(diff)[:30]))
        if r != QMessageBox.StandardButton.Yes:
            return
        for n in diff:
            self.project.blocks[n] = copy.deepcopy(self.store.blocks[n])
            bk.ensure_layers(self.project, self.project.blocks[n])
        self.refresh_layers()
        self._refresh_all()
        self._dirty_library()

    def on_choose_library(self):
        from ..libstore import LibraryStore
        d = QFileDialog.getExistingDirectory(self, "Shared block library folder", str(self.store.root))
        if d:
            self._set_library(d)

    def on_default_library(self):
        self._set_library(None)

    def _set_library(self, root):
        from ..libstore import LibraryStore
        try:
            QSettings("Electro_qt", "Electro_qt").setValue("library_root", root or "")
        except Exception:        # noqa: BLE001
            pass
        self.store = LibraryStore(root)
        self._hook_store()
        self._refresh_library()
        self._library_status()

    def _library_status(self):
        n = len(self.store.errors)
        self.statusBar().showMessage(f"Library: {self.store.root}  ({len(self.store.blocks)} block(s)"
                                     + (f", {n} file(s) could not be read" if n else "") + ")")

    def on_edit_library(self):
        """Open the library folder in the file manager so blocks can be copied, pasted and
        dragged in; OK reloads the library, Cancel leaves it as it is."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        root = str(self.store.root)
        os.makedirs(root, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(root))
        box = QMessageBox(QMessageBox.Icon.Question, "Edit library",
                          f"The library folder is open:\n{root}\n\nCopy, paste, drag and drop block files "
                          "(.eqblock) and folders there.\n\nOK reloads the library; Cancel leaves it as it is.",
                          QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel, self)
        if box.exec() == QMessageBox.StandardButton.Ok:
            self.on_reload_library()

    def on_reload_library(self):
        self.store.reload()
        self._refresh_library()
        self._library_status()
        if self.store.errors:
            QMessageBox.warning(self, "Library", "Some library files were skipped:\n\n"
                                + "\n".join(self.store.errors[:20]))

    def on_new_folder(self, parent):
        name, ok = QInputDialog.getText(self, "New folder", "Folder name:" + (f"\n(inside {parent})" if parent else ""))
        name = name.strip().replace("/", "-")
        if ok and name:
            try:
                self.store.new_folder(f"{parent}/{name}" if parent else name)
            except OSError as ex:
                QMessageBox.warning(self, "Library", str(ex)); return
            self._refresh_library()

    def on_rename_folder(self, path):
        leaf = path.rsplit("/", 1)[-1]
        name, ok = QInputDialog.getText(self, "Rename folder", "New name:", text=leaf)
        name = name.strip().replace("/", "-")
        if not ok or not name or name == leaf:
            return
        new = (path.rsplit("/", 1)[0] + "/" + name) if "/" in path else name
        try:
            self.store.rename_folder(path, new)
        except (ValueError, OSError) as ex:
            QMessageBox.warning(self, "Rename folder", str(ex)); return
        self._refresh_library()

    def on_delete_folder(self, path):
        r = QMessageBox.question(self, "Delete folder",
                                 f"Delete the folder '{path}'? Blocks inside move up one level.")
        if r != QMessageBox.StandardButton.Yes:
            return
        try:
            self.store.delete_folder(path)
        except (ValueError, OSError) as ex:
            QMessageBox.warning(self, "Delete folder", str(ex)); return
        self._refresh_library()

    def on_export_library(self, kind="all", value=""):
        import xml.etree.ElementTree as ET
        st = self.store
        if kind == "block":
            b = self._find_block(value)
            blocks, folders, strip = ([b] if b else []), [], None
        elif kind == "folder":
            inside = lambda f: f == value or f.startswith(value + "/")
            blocks = [b for b in st.blocks.values() if inside(b.folder)]
            folders = [f for f in st.folders if inside(f)]
            strip = value.rsplit("/", 1)[0] if "/" in value else ""
        else:
            blocks, folders, strip = list(st.blocks.values()), list(st.folders), ""
        if not blocks and not folders:
            QMessageBox.information(self, "Export library", "There is nothing to export."); return
        path, _ = QFileDialog.getSaveFileName(self, "Export library", "", "Electro_qt library (*.eqlib)")
        if not path:
            return

        def rel(f):                                     # folder path as stored in the file
            if strip is None:
                return ""
            return f[len(strip):].lstrip("/") if strip and f.startswith(strip) else f
        root = ET.Element("library")
        for f in folders:
            ET.SubElement(root, "folder", path=rel(f))
        for b in blocks:
            el = xmlio.block_to_xml(b)
            el.set("folder", rel(b.folder) if kind != "block" else "")
            root.append(el)
        ET.indent(root)
        ET.ElementTree(root).write(path if path.endswith(".eqlib") else path + ".eqlib",
                                   encoding="utf-8", xml_declaration=True)
        self.statusBar().showMessage(f"Exported {len(blocks)} block(s)")

    def on_import_library(self, folder=""):
        import xml.etree.ElementTree as ET
        path, _ = QFileDialog.getOpenFileName(self, "Import library", "", "Electro_qt library (*.eqlib)")
        if not path:
            return

        def join(a, b):
            return "/".join(x for x in (a, b) if x)
        try:
            root = ET.parse(path).getroot()
            added = renamed = 0
            for f in root.findall("folder"):
                full = join(folder, f.get("path", ""))
                if full:
                    self.store.new_folder(full)
            for el in root.findall("block"):
                b = xmlio.block_from_xml(el)
                b.folder = join(folder, b.folder)
                new = self.store.unique_name(b.name, also=self.project.blocks)
                if new != b.name:
                    renamed += 1
                    b.name = new
                self.store.save_block(b)
                added += 1
        except Exception as ex:            # noqa: BLE001 - surface any file problem
            QMessageBox.critical(self, "Import failed", str(ex)); return
        self._refresh_library()
        QMessageBox.information(self, "Import library",
                                f"{added} block(s) added" + (f"; {renamed} renamed because the name was in use." if renamed else "."))

    def on_bom_addendum(self):
        from .bomitemdlg import AddendumDialog
        dlg = AddendumDialog(self, self.project.addendum)
        if dlg.exec():
            self.project.addendum = dlg.result_rows()
            self._extra_dirty = True
            self._title()

    def on_export(self, kind):
        from .. import reports
        from PySide6.QtWidgets import QFileDialog
        if kind == "bom":
            header, rows = reports.bom(self.project); title, stem = "Bill of materials", "bom"
        elif kind == "labels":
            header, rows = reports.LABEL_HEADER, reports.wire_labels(self.project); title, stem = "Wire labels", "wire_labels"
        else:
            header, rows = reports.WIRE_HEADER, reports.wire_list(self.project); title, stem = "Wire list", "wire_list"
        if not rows:
            QMessageBox.information(self, title, "Nothing to export yet." + (
                "" if kind == "bom" else " Number the wires first (Sheet > Update wire numbers)."))
            return
        base = os.path.splitext(self.path)[0] if getattr(self, "path", None) else stem
        path, _ = QFileDialog.getSaveFileName(self, f"Export {title}", f"{base}_{stem}.csv" if base != stem else f"{stem}.csv",
                                              "CSV (*.csv)")
        if not path:
            return
        try:
            reports.write_csv(path, header, rows)
        except OSError as e:
            QMessageBox.warning(self, title, f"Could not write the file:\n{e}"); return
        self.statusBar().showMessage(f"{title}: {len(rows)} row(s) written to {path}", 8000)
        from .resultdlg import ExportResultDialog
        warn = []
        if kind == "bom":
            placed = [r for r in rows if r[5] not in ("BOM item", "Addendum")]
            parts = sum(int(reports.qty_value(r[1])) for r in placed)
            summary = f"Bill of materials: {len(rows)} line(s), {parts} placed part(s)" + (
                f" and {len(rows) - len(placed)} BOM item / addendum line(s)" if len(placed) != len(rows) else "") + \
                ". Off-page connectors are not listed."
            missing = reports.bom_missing_part_numbers(rows)
            if missing:
                n = int(sum(reports.qty_value(q) for _, q, _ in missing))
                warn.append(f"Part Number is blank for {n} part(s) on {len(missing)} line(s):")
                warn += [f"   {name} x{q}" + (f"  ({tags})" if tags else "") for name, q, tags in missing[:15]]
                if len(missing) > 15:
                    warn.append(f"   ... and {len(missing) - 15} more line(s)")
        elif kind == "labels":
            summary = f"Wire labels: {len(rows)} label(s) generated for {len(rows) // 2} wire(s) (two per wire)."
        else:
            summary = f"Wire list: {sum(1 for r in rows if r[0] not in (reports.SUBTOTAL, reports.TOTAL))} wire(s), " \
                      "grouped by size / type with subtotals."
        ExportResultDialog(self, f"{title} exported", [path], summary, warn).exec()

    def _export_target(self, kind):
        """Folder for exports (next to the project file), asking to save the project first."""
        from .. import exportnames
        if not getattr(self, "path", None):
            QMessageBox.information(self, "Export", f"Save the project first: the {kind} folder is created next to it.")
            self.on_save_as()
            if not getattr(self, "path", None):
                return None
        return exportnames.export_folder(self.path, kind)

    def on_export_dxf(self, every):
        """Drawings as DXF into <project folder>/dxf, one file per sheet named after its tab. Parts become
        DXF blocks (INSERT) carrying TAG / DESCRIPTION / PART_NUMBER / MANUFACTURER / XREF / terminal attributes."""
        from .. import dxfexport
        try:
            import ezdxf  # noqa: F401
        except ImportError:
            QMessageBox.warning(self, "DXF export", "DXF export needs the ezdxf package:\n\n    pip install ezdxf")
            return
        sc = self.scene_
        if not every and (sc is None or sc.block_edit):
            QMessageBox.information(self, "DXF export", "Open a sheet first."); return
        folder = self._export_target("dxf")
        if not folder:
            return
        from .resultdlg import ExportProgressDialog
        from .. import exportnames
        prog = None
        try:
            nb.update(self.project)
            pages = sorted(self.project.sheets) if every else [sc.sheet.page]
            os.makedirs(folder, exist_ok=True)
            jobs = [(os.path.join(folder, exportnames.sheet_stem(self.project.sheets[pg]) + ".dxf"), pg) for pg in pages]
            prog = ExportProgressDialog(self, "DXF export", [os.path.basename(j[0]) for j in jobs])
            prog.show()
            paths = []
            for i, (path, pg) in enumerate(jobs):
                prog.start(i)
                dxfexport.export_sheet(self.project, self.project.sheets[pg], path)
                paths.append(path)
                prog.file_done(i)
            prog.close()
        except Exception as e:                           # noqa: BLE001 - show whatever ezdxf / the disk says
            import traceback
            errlog.exception("DXF export")
            if prog is not None:
                prog.close()
            box = QMessageBox(QMessageBox.Icon.Warning, "DXF export", f"Could not write the DXF:\n{type(e).__name__}: {e}", parent=self)
            box.setDetailedText(traceback.format_exc())
            box.exec(); return
        self.statusBar().showMessage(f"DXF: {len(paths)} file(s) written to {folder}", 10000)
        from .resultdlg import ExportResultDialog
        ExportResultDialog(self, "DXF export", paths, f"DXF: {len(paths)} file(s) written, one per sheet.").exec()

    def on_export_pdf(self, every):
        """PDF into <project folder>/pdf: one file per sheet named after its tab, plus (all sheets) one merged
        file named after the job."""
        from .. import exportnames
        from .pdfexport import write_pdf
        sc = self.scene_
        if not every and (sc is None or sc.block_edit):
            QMessageBox.information(self, "PDF export", "Open a sheet first."); return
        folder = self._export_target("pdf")
        if not folder:
            return
        from .resultdlg import ExportProgressDialog
        prog = None
        try:
            os.makedirs(folder, exist_ok=True)
            nb.update(self.project)
            pages = sorted(self.project.sheets) if every else [sc.sheet.page]
            sheets = [self.project.sheets[p] for p in pages]
            refs = self._reference_keys() if every else []
            merged = every and (len(sheets) > 1 or bool(refs))
            job = exportnames.job_stem(self.project, self.path) if merged else ""
            jobs = [(os.path.join(folder, exportnames.sheet_stem(sh) + ".pdf"), [sh], exportnames.tab_label(sh))
                    for sh in sheets]
            if merged:
                jobs.append((os.path.join(folder, job + ".pdf"), sheets, job))
            prog = ExportProgressDialog(self, "PDF export", [os.path.basename(j[0]) for j in jobs])
            prog.show()
            written, note = [], ""
            for i, (path, shs, title) in enumerate(jobs):
                prog.start(i)
                write_pdf(path, self.project, shs, title); written.append(path)
                if merged and i == len(jobs) - 1 and refs:    # reference PDFs follow the drawings in the job file
                    from .. import pdfmerge
                    if not pdfmerge.available():
                        note = " The reference PDFs were left out: pip install pypdf to add them."
                    else:
                        bad = pdfmerge.append_pdfs(path, [self.project.assets[k] for k in refs])
                        note = f" Reference PDFs added: {len(refs) - len(bad)}." + \
                               (f" Could not read: {', '.join(refs[i][4:] for i in bad)}." if bad else "")
                prog.file_done(i)
            prog.close()
        except Exception as e:                           # noqa: BLE001
            import traceback
            errlog.exception("PDF export")
            if prog is not None:
                prog.close()
            box = QMessageBox(QMessageBox.Icon.Warning, "PDF export", f"Could not write the PDF:\n{type(e).__name__}: {e}", parent=self)
            box.setDetailedText(traceback.format_exc())
            box.exec(); return
        self.statusBar().showMessage(f"PDF: {len(written)} file(s) written to {folder}", 10000)
        from .resultdlg import ExportResultDialog
        n = len(sheets)
        ExportResultDialog(self, "PDF export", written, f"PDF: {len(written)} file(s) written ({n} sheet file(s)" +
                           (", plus the merged job file)." if every and (n > 1 or refs) else ").") + note).exec()

    def on_letter_rules(self):
        from .ruledlg import RulesDialog
        dlg = RulesDialog(self, self.project.prefix_rules)
        if dlg.exec():
            self.project.prefix_rules = dlg.rules()
            self._extra_dirty = True
            self._title()

    def on_update_numbers(self):
        """Update wire numbers, with the Number wires scripts around it (the project is saved before each)."""
        top = not getattr(self, "_num_depth", 0)
        self._num_depth = getattr(self, "_num_depth", 0) + 1
        try:
            if top:
                if self._hooks_on("number_wires", "pre") and self.path:
                    self.on_save()
                if not self.run_hook("number_wires", "pre", cancel=True):
                    return
            self._update_numbers()
            if top:
                if self._hooks_on("number_wires", "post") and self.path:
                    self.on_save()
                self.run_hook("number_wires", "post")
        finally:
            self._num_depth -= 1

    def _update_numbers(self):
        rep = nb.update(self.project)
        n = 0
        for sc in self._sheet_scenes():
            lst = rep.changes.get(sc.sheet.page, [])
            if lst:
                sc.undo.push(EditCmd(sc, "Update wire numbers", modify=[(l, {"number": num}) for l, num in lst]))
                n += len(lst)
        renames = nb.goto_renames(self.project)             # goto connectors follow their wire's new number
        if renames:
            self.apply_connector_renames(dict(renames))
        self.statusBar().showMessage(f"Wire numbers: {rep.numbered} of {rep.nets} wire(s) numbered, {n} line(s) changed"
                                     + (f", {len(renames)} goto name(s) updated" if renames else ""))
        warnings = list(rep.warnings)
        if rep.overrides and not getattr(self, "_releasing", False):
            r = QMessageBox.question(self, "Typed wire numbers",
                                     f"{len(rep.overrides)} wire(s) have a typed (override) number, so Update leaves them "
                                     "alone - they will not follow a moved sheet.\n\nSwitch them back to automatic and "
                                     "update again? (Locked numbers stay.)")
            if r == QMessageBox.StandardButton.Yes:
                for sc in self._sheet_scenes():
                    lines = [l for pg, net in rep.overrides if pg == sc.sheet.page for l in net.lines
                             if l.number is not None and l.number.mode == "override"]
                    if lines:
                        sc.undo.push(EditCmd(sc, "Release typed numbers",
                                             modify=[(l, {"number": m.WireNumber("auto", l.number.value)}) for l in lines]))
                self._releasing = True
                try:
                    self.on_update_numbers()
                finally:
                    self._releasing = False
                return
        if rep.duplicates:
            lines = []
            for val, members in rep.duplicates:
                where = ", ".join(f"{pg:02d}/{bk.zone_text(self.project.sheets[pg], *net.anchor)}" for pg, net in members)
                lines.append(f"{val}  (sheet/zone {where})")
            r = QMessageBox.question(self, "Duplicate wire numbers",
                                     "These numbers are used by more than one wire:\n\n" + "\n".join(lines[:20])
                                     + ("\n..." if len(lines) > 20 else "")
                                     + "\n\nApply a goto? Wires are taken two at a time (sheet / position order): the first pair "
                                       "gets a From and a To connector named NUMBER-1, the next pair NUMBER-2 ... The wire "
                                       "numbers are not changed. Wires tied by connectors are not duplicates.")
            if r == QMessageBox.StandardButton.Yes:
                self.apply_goto(nb.goto_duplicates(self.project, rep.duplicates))
                warnings = [w for w in warnings if not w.startswith("Number ")]
        if warnings:
            QMessageBox.warning(self, "Wire number warnings", "\n".join(warnings[:30])
                                + ("\n..." if len(warnings) > 30 else ""))
        if rep.nets == 0:
            QMessageBox.information(self, "Wire numbers",
                                    "No numbered wire lines were found. Wires must be on a wire layer with "
                                    "'numbered' ticked (Layers...), and a wire must be marked: right-click > Mark wire.")

    def apply_connector_renames(self, mapping):
        """Rename off-page connectors {old tag: new tag} on every sheet (undoable per sheet)."""
        for sc in self._sheet_scenes():
            mods = [(r, {"tag": mapping[r.tag]}) for r in walk(sc.sheet.entities)
                    if isinstance(r, m.BlockRef) and r.tag in mapping
                    and getattr(self.project.blocks.get(r.block), "connector", 0)]
            if mods:
                sc.undo.push(EditCmd(sc, "Rename gotos", modify=mods))
        self._refresh_xrefs()

    def _redraw_wire_labels(self):
        for sc in self._sheet_scenes():
            sc.refresh_wire_labels()

    def apply_goto(self, pairs, numbers=None):
        """pairs = [(name, (page, Net) for the From or None, (page, Net) for the To)]: a From and a To
        connector block, both called `name`, go on a free end of each wire. numbers = {id(net): value}
        also gives that wire the number."""
        if not pairs:
            return
        for kind in ("from", "to"):                      # make sure the two blocks exist
            blk = bk.default_connector_block(kind)
            if blk.name not in self.project.blocks:
                import copy
                self.project.blocks[blk.name] = copy.deepcopy(blk)
                if blk.name not in self.store.blocks:
                    try:
                        self.store.new_folder(blk.folder)
                        self.store.save_block(blk)
                        self._dirty_library()
                    except OSError:
                        pass
        placed, problems = 0, []
        for name, a, b in pairs:
            put, bad = nb.goto_connectors(self.project, a, b, name)
            problems += bad
            if len(put) < (1 if a is None else 2):
                continue
            for pg, kind, pt, rot, nm in put:
                sc = next((x for x in self._sheet_scenes() if x.sheet.page == pg), None)
                if sc is not None:
                    sc.place_block(kind, pt, rot, False, tag=nm)
                    placed += 1
            if numbers and id(b[1]) in numbers:
                sc = next((x for x in self._sheet_scenes() if x.sheet.page == b[0]), None)
                if sc is not None:
                    sc.undo.push(EditCmd(sc, "Goto number", modify=[(l, {"number": m.WireNumber("override", numbers[id(b[1])])})
                                                                     for l in b[1].lines]))
        self._refresh_xrefs()
        self.statusBar().showMessage(f"Goto: {placed} connector(s) placed", 8000)
        if problems:
            QMessageBox.warning(self, "Goto", "\n".join(problems[:20]) + "\n\nPlace those connectors by hand "
                                "(Library > GOTO), giving both the same name.")

    def apply_number_plan(self, plan, label):
        """plan = [(page, lines, WireNumber)] -> undoable edits on each sheet's own scene."""
        per = {}
        for pg, lines, num in plan:
            per.setdefault(pg, []).extend((l, {"number": num}) for l in lines)
        for sc in self._sheet_scenes():
            if sc.sheet.page in per:
                sc.undo.push(EditCmd(sc, label, modify=per[sc.sheet.page]))

    def on_rule_check(self):
        from .. import rules, reports
        from .checkdlg import RuleCheckDialog

        def goto(page, x, y):
            for i in range(self.tabs.count()):
                v = self.tabs.widget(i)
                sc = v.scene() if v is not None else None
                if sc is not None and not sc.block_edit and sc.sheet.page == page:
                    self.tabs.setCurrentIndex(i)
                    v.centerOn(x, y)
                    return

        def export(issues):
            from PySide6.QtWidgets import QFileDialog
            base = os.path.splitext(self.path)[0] if getattr(self, "path", None) else "rule_check"
            path, _ = QFileDialog.getSaveFileName(self, "Export rule check", f"{base}_rule_check.csv", "CSV (*.csv)")
            if path:
                try:
                    reports.write_csv(path, rules.HEADER, rules.as_rows(issues))
                except OSError as e:
                    QMessageBox.warning(self, "Rule check", f"Could not write the file:\n{e}")

        old = getattr(self, "_check_dlg", None)
        if old is not None:
            old.close()
        self._check_dlg = RuleCheckDialog(self, lambda: rules.check(self.project), goto, export)
        self._check_dlg.show()

    def on_update_tags(self):
        r = QMessageBox.question(self, "Update device tags",
                                 "Recompute all automatic device tags (prefix + page + zone, letter on a clash)?\n"
                                 "Tags you typed yourself are kept. This clears undo history.")
        if r != QMessageBox.StandardButton.Yes:
            return
        n = bk.update_tags(self.project)
        self._refresh_all()
        for sc in self._scenes():
            sc.undo.clear()
        self._extra_dirty = self._extra_dirty or n > 0
        self._title()
        self.statusBar().showMessage(f"{n} tag(s) changed")
        broken = bk.broken_links(self.project)
        if broken:
            QMessageBox.warning(self, "Tag links",
                                "These parts take their tag from a block that no longer exists (tag kept as is):\n\n"
                                + "\n".join(f"{r.block} on sheet {pg:02d}, tag {r.tag}" for pg, r in broken[:25]))
        dups = bk.duplicate_tags(self.project)
        if dups:
            lines = [f"{t}: " + ", ".join(f"{r['block']} ({r['page']:02d}-{r['zone']})" for r in rows)
                     for t, rows in sorted(dups.items())]
            QMessageBox.information(self, "Tags used more than once",
                                    "These tags appear on more than one part. That is expected for a coil and its "
                                    "contacts; check the rest:\n\n" + "\n".join(lines[:25]))

    def on_wires(self):
        from .. import wires
        wires.adopt_wire_layers(self.project)
        sc = self.scene_
        used = {e.style.layer for s in self.project.sheets.values() for e in walk(s.entities)}
        dlg = WiresDialog(self, self.project.multiline_presets, self.project.layers, self.project.schemes,
                          self.project.prefix_rules, used)
        if not dlg.exec():
            return
        before = sc.capture_layer_state()
        self.project.schemes = dlg.result_schemes()
        renames = dlg.result_renames()
        for old, new in renames.items():                       # a renamed wire layer is renamed everywhere
            lay = self.project.layers.pop(old, None)
            if lay is not None:
                lay.name = new
                self.project.layers[new] = lay
            for s in self.project.sheets.values():
                for e in walk(s.entities):
                    if e.style.layer == old:
                        e.style.layer = new
            for s2 in self._scenes():
                if s2.current_layer == old:
                    s2.current_layer = new
        keep = wires.apply_sets(self.project, dlg.result_presets(),
                                {renames.get(u, u) for u in used})
        for s in self.project.sheets.values():
            for e in walk(s.entities):
                if isinstance(e, m.Line):
                    if sc.is_numbered_wire(e.style.layer):
                        e.number = e.number or m.WireNumber("auto", "")
                    else:
                        e.number = None
        if keep:                                               # still drawn on: stay as one-wire sets
            wires.adopt_wire_layers(self.project)
            QMessageBox.information(self, "Wires", "These layers still have drawing objects on them, so they were "
                                    "kept as one-wire sets: " + ", ".join(keep))
        sc.undo.push(LayerStateCmd(sc, before, sc.capture_layer_state()))
        self._extra_dirty = True
        self.refresh_layers()
        self.refresh_presets()
        self._title()
        self.view.setFocus()

    def on_grid_divisions(self):
        n, ok = QInputDialog.getInt(self, "Grid divisions",
                                    "Grid lines between the major (row-centre) lines\n(0 = none, 1 = one line halfway):",
                                    self.scene_.sheet.grid_divisions, 0, 9)
        if ok:
            self.scene_.apply_grid_divisions(n)
            self._extra_dirty = True
            self._title()

    # ------------------------------------------------------------ sheets
    def _refresh_all(self, deferred=False):
        """Redraw every sheet. deferred: the visible one now, the others one by one afterwards (the window stays
        usable instead of freezing while all nine sheets of a big job are rebuilt)."""
        if not deferred:
            for sc in self._scenes():
                sc.rebuild()
            return
        from PySide6.QtCore import QTimer
        cur = self.scene_
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if cur is not None:
                cur.rebuild()
        finally:
            QApplication.restoreOverrideCursor()
        rest = [sc for sc in self._scenes() if sc is not cur]
        self._pending_rebuild = rest

        def nxt():
            if self._pending_rebuild is not rest or not rest:
                self.statusBar().clearMessage(); return
            sc = rest.pop(0)
            try:
                sc.rebuild()
            except RuntimeError:                            # its tab was closed meanwhile
                pass
            self.statusBar().showMessage(f"Updating sheets... {len(rest)} left")
            QTimer.singleShot(0, nxt)
        QTimer.singleShot(0, nxt)

    def on_add_sheet(self):
        names = list(self.project.templates)
        if not names:
            self.project.templates.update(default_templates())
            names = list(self.project.templates)
        name, ok = QInputDialog.getItem(self, "Add sheet", "Template:", names, 0, False)
        if not ok:
            return
        page = max(self.project.sheets, default=0) + 1
        if page > 99:
            QMessageBox.warning(self, "Add sheet", "A project holds at most 99 sheets."); return
        sheet = sheet_from_template(self.project.templates[name], page, "")
        page = self.project.add_sheet_before_panels(sheet)          # panel layouts stay last
        sheet.title = f"Sheet {page}"
        first_panel = next((i for i in range(self.tabs.count()) if self.tabs.widget(i).scene().sheet.panel
                            and not self.tabs.widget(i).scene().block_edit), None)
        i = self._add_tab(sheet, first_panel)
        self.tabs.setCurrentIndex(i)
        self._retitle_tabs()
        self._refresh_all()                        # "01 OF 02" etc. on every sheet
        self._extra_dirty = True
        self._title()

    # ------------------------------------------------------------ panel layout
    def on_new_panel(self):
        from .paneldlg import NewPanelDialog
        from .. import panel as pn, model as mm
        dlg = NewPanelDialog(self, list(self.project.blocks.values()))
        if not dlg.exec():
            return
        title, w, h, block = dlg.values()
        depth = 0.0
        if block:
            b = self.project.blocks[block]
            w, h, depth = b.fp_w, b.fp_h, b.fp_d
        page = max(self.project.sheets, default=0) + 1
        if page > 99:
            QMessageBox.warning(self, "Panel layout", "A project holds at most 99 sheets."); return
        margin = 2.0
        sheet = mm.Sheet(page, title, row_pitch=1.0, grid_divisions=3, width=max(w + 2 * margin, 8.0),
                         height=max(h + 2 * margin, 6.0), zone0_y=margin, grid_x0=0.0)
        sheet.panel = True
        self.project.add_sheet(sheet)
        i = self._add_tab(sheet)
        self.tabs.setCurrentIndex(i)
        sc = self.scene_
        plate = mm.PanelObj("plate", sheet.width / 2, sheet.height / 2, w, h, depth=depth, block=block,
                            style=mm.Style(layer=sc.panel_layer("plate")))
        sc.add_entities([plate], "Back plate")
        sc.apply_grid_divisions(3)
        self.view.zoom_extents()
        self._extra_dirty = True
        self._title()
        self._refresh_parts()
        self.statusBar().showMessage("Panel layout started. Panel > Insert DIN rail / wire duct, or double-click a part in Panel parts", 10000)

    def _panel_scene(self):
        sc = self.scene_
        if sc is None or not sc.sheet.panel:
            QMessageBox.information(self, "Panel layout", "Open a panel layout sheet first (Panel > New panel layout...).")
            return None
        return sc

    def on_insert_run(self, kind):
        from .paneldlg import InsertRunDialog
        sc = self._panel_scene()
        if sc is None:
            return
        dlg = InsertRunDialog(self, kind)
        if not dlg.exec():
            return
        sc.panel_spec, sc.panel_rot = dlg.spec(), 0.0
        sc.request_tool("panel")
        self.view.setFocus()

    def on_place_panel_part(self, tag, block):
        from .. import panel as pn
        sc = self._panel_scene()
        if sc is None:
            return
        blk = pn.effective_block(self.project, self.project.blocks.get(block), tag)
        part = pn.footprint_part(blk, tag)
        if part is None:
            QMessageBox.information(self, "Panel layout", f"{block} ({tag}) has no footprint yet.\nDouble-click the part on the schematic and fill in "
                                    "Panel footprint (or paste its manufacturer / part number if it has a saved profile).")
            return
        sc.panel_spec = {"kind": "part", "w": part.w, "h": part.h, "depth": part.depth, "block": block, "tag": tag,
                         "mount": part.mount, "cl": part.cl}
        sc.panel_rot = 0.0
        sc.request_tool("panel")
        self.view.setFocus()

    def _footprint_blocks(self):
        """Every block (project + library) that has a panel footprint."""
        seen = {}
        for src in (self.store.blocks.values(), self.project.blocks.values()):
            for b in src:
                seen[b.name] = b
        return [b for b in seen.values() if b.fp_w > 0 and b.fp_h > 0 and b.mount]

    def _terminal_blocks(self):
        """Blocks in the library folder Terminals (or a sub-folder) that have a footprint."""
        return [b for b in self._footprint_blocks() if b.folder.split("/")[0].strip().lower() == "terminals"]

    def on_add_terminals(self):
        import copy
        from .paneldlg import TerminalsDialog
        from .. import panel as pn
        sc = self._panel_scene()
        if sc is None:
            return
        dlg = TerminalsDialog(self, self._terminal_blocks(), lambda prefix: pn.next_ident(self.project, prefix))
        if not dlg.exec():
            return
        name, qty, ident, first = dlg.values()
        blk = self._find_block(name)
        if blk is None:
            return
        if name not in self.project.blocks:                 # a library block comes into the project when used
            self.project.blocks[name] = copy.deepcopy(blk)
            self._refresh_library(); self._extra_dirty = True
        one = pn.footprint_terminals(self.project.blocks[name], qty)
        sc.panel_spec = {"kind": "terminals", "w": one.w, "h": one.h, "depth": one.depth, "block": name,
                         "mount": one.mount, "cl": one.cl, "qty": one.qty,
                         "ident": ident, "first": first}
        sc.panel_rot = 0.0
        sc.request_tool("panel")
        self.view.setFocus()

    def on_dimension(self):
        sc = self._panel_scene()
        if sc is None:
            return
        sc.request_tool("dim")
        self.view.setFocus()

    def on_panel_units(self):
        sc = self._panel_scene()
        if sc is None:
            return
        cur = 1 if sc.sheet.dim_units == "mm" else 0
        name, ok = QInputDialog.getItem(self, "Dimension units", "Show dimensions in:", ["inches", "millimetres"], cur, False)
        if ok:
            sc.sheet.dim_units = "mm" if name.startswith("mill") else "in"
            sc.rebuild()
            self._extra_dirty = True
            self._title()

    def on_panel_size(self):
        from .paneldlg import PanelSizeDialog
        from ..ui.commands import EditCmd
        from .. import model as mm
        sc = self.scene_
        sel = [e for e in sc.selected_entities() if isinstance(e, mm.PanelObj)] if sc is not None else []
        if len(sel) != 1:
            QMessageBox.information(self, "Size", "Select one rail, duct or back plate first."); return
        e = sel[0]
        dlg = PanelSizeDialog(self, e)
        if dlg.exec():
            v = dlg.values()
            sc.undo.push(EditCmd(sc, "Size", modify=[(e, v)]))

    def on_panel_gap(self):
        sc = self.scene_
        if sc is None:
            return
        v, ok = QInputDialog.getDouble(self, "Spacing", "Gap kept when snapping to another object (inches):",
                                       sc.panel_gap, 0.0, 100.0, 3)
        if ok:
            for s in self._scenes():
                s.panel_gap = v

    def on_panel_check(self):
        from .. import panel as pn
        sc = self._panel_scene()
        if sc is None:
            return
        probs = pn.problems(sc.sheet)
        QMessageBox.information(self, "Check layout", "\n".join(probs) if probs else "No overlaps or parts off the plate / rail.")

    def _refresh_parts(self):
        self.parts.refresh(self.project)

    def _retitle_tabs(self):
        for i in range(self.tabs.count()):
            v = self.tabs.widget(i)
            sc = v.scene() if v is not None else None
            if sc is not None and not sc.block_edit:
                self.tabs.setTabText(i, self._tab_label(sc.sheet))

    def _renumbered(self, changed):
        self._retitle_tabs()
        self._refresh_all()
        self._extra_dirty = True
        self._title()
        if changed:
            txt = ", ".join(f"{a:02d} -> {b:02d}" for a, b in sorted(changed.items()))
            self.statusBar().showMessage(f"Sheets renumbered ({txt}). Press Update wire numbers to refresh wire numbers.", 12000)

    def on_renumber_sheets(self):
        """Sheet > Renumber sheets: close the gaps (also done automatically when a sheet is deleted)."""
        changed = self.project.renumber_sheets()
        if not changed:
            QMessageBox.information(self, "Renumber sheets", "The sheets are already numbered 01, 02, 03 ... with no gaps.")
            return
        self._renumbered(changed)

    def on_move_sheet(self):
        """Sheet > Move sheet: give the current sheet another position (2 -> 3: the old 3 becomes 2). Tabs, PAGE n OF m
        and goto targets follow; press Update wire numbers and the goto connectors are renamed to the new numbers."""
        sc = self.scene_
        if sc is None or sc.block_edit:
            QMessageBox.information(self, "Move sheet", "Open a sheet first."); return
        sh = sc.sheet
        if sh.cover:
            QMessageBox.information(self, "Move sheet", "The cover sheet always stays first."); return
        n = sum(1 for x in self.project.sheets.values() if not x.cover)
        if n < 2:
            QMessageBox.information(self, "Move sheet", "There is only one numbered sheet."); return
        new, ok = QInputDialog.getInt(self, "Move sheet", f"Move sheet {sh.page:02d} to position (1 - {n}):", sh.page, 1, n)
        if not ok or new == sh.page:
            return
        changed = self.project.move_sheet(sh.page, new)
        self._renumbered(changed)
        for i in range(self.tabs.count()):                   # tabs follow the new order
            v = self.tabs.widget(i)
            if v is not None and v.scene() is sc:
                self.tabs.setCurrentIndex(i)
        self._reorder_tabs()
        self.statusBar().showMessage(f"Sheet moved to {new:02d}. Press Update wire numbers: the numbers and the goto "
                                     "connector names follow.", 12000)

    def _reorder_tabs(self):
        """Sheet tabs in page order (block / DXF tabs keep their place after them)."""
        bar = self.tabs.tabBar()
        order = sorted(range(self.tabs.count()), key=lambda i: (
            self.tabs.widget(i).scene().block_edit is not None, self.tabs.widget(i).scene().sheet.page, i))
        cur = self.tabs.currentWidget()
        widgets = [self.tabs.widget(i) for i in order]
        for target, w in enumerate(widgets):
            cur_i = next(i for i in range(self.tabs.count()) if self.tabs.widget(i) is w)
            if cur_i != target:
                bar.moveTab(cur_i, target)
        self.tabs.setCurrentWidget(cur)
        self._retitle_tabs()

    def on_sheet_type(self):
        """Sheet > Sheet type: switch the current sheet between 1 column (zones 00-24) and 2 columns (00-49)."""
        from ..templates import columns_of, set_columns
        sc = self.scene_
        if sc is None or sc.block_edit:
            QMessageBox.information(self, "Sheet type", "Open a sheet first."); return
        sh = sc.sheet
        if sh.cover or (sh.width, sh.height) != (17.0, 11.0):
            QMessageBox.information(self, "Sheet type", "Only the 11x17 sheets have a 1 / 2 column type."); return
        names = ["1 column (zones 00-24)", "2 columns (zones 00-49)"]
        cur = columns_of(sh) - 1
        name, ok = QInputDialog.getItem(self, "Sheet type", f"Sheet {sh.page:02d} is now {names[cur]}. Change to:",
                                        names, 1 - cur, False)
        if not ok or names.index(name) == cur:
            return
        set_columns(sh, names.index(name) + 1)
        self._refresh_all()
        self._extra_dirty = True
        self._title()
        self.statusBar().showMessage(f"Sheet {sh.page:02d} is now {name}. Zones changed: press Update wire numbers.", 12000)

    def on_add_cover(self):
        """Sheet > Add cover sheet: page 00, first tab, not numbered; the title block gives way to the border."""
        from ..templates import cover_sheet
        if any(x.cover for x in self.project.sheets.values()):
            QMessageBox.information(self, "Cover sheet", "The project already has a cover sheet."); return
        if 0 in self.project.sheets:
            QMessageBox.warning(self, "Cover sheet", "Page 00 is already in use."); return
        sheet = cover_sheet()
        self.project.add_sheet(sheet)
        i = self._add_tab(sheet, index=0)
        self.tabs.setCurrentIndex(i)
        self._refresh_all()
        self._extra_dirty = True
        self._title()
        self.statusBar().showMessage("Cover sheet added. Double-click the text to edit it; Sheet > Cover sheet image... adds a picture", 10000)

    def _pick_image(self, title):
        from PySide6.QtCore import QByteArray, QBuffer, QIODevice
        from PySide6.QtGui import QImage
        path, _ = QFileDialog.getOpenFileName(self, title, "", "Images (*.png *.jpg *.jpeg *.bmp *.gif)")
        if not path:
            return None
        img = QImage(path)
        if img.isNull():
            QMessageBox.warning(self, title, "That file could not be read as an image."); return None
        if max(img.width(), img.height()) > 1600:          # keep the project file small
            img = img.scaled(1600, 1600, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        return bytes(ba)

    def on_cover_image(self):
        if not any(x.cover for x in self.project.sheets.values()):
            QMessageBox.information(self, "Cover sheet image", "Add a cover sheet first (Sheet > Add cover sheet)."); return
        data = self._pick_image("Cover sheet image")
        if data is None:
            return
        self.project.assets["cover.png"] = data
        self.project.info["cover_image"] = "cover.png"
        self._refresh_all()
        self._extra_dirty = True
        self._title()

    def on_remove_cover_image(self):
        self.project.info.pop("cover_image", None)
        self.project.assets.pop("cover.png", None)
        self._refresh_all()
        self._extra_dirty = True
        self._title()

    def on_delete_sheet(self):
        if sum(1 for x in self.project.sheets.values() if not x.cover) <= 1 and not self.scene_.sheet.cover:
            QMessageBox.information(self, "Delete sheet", "A project needs at least one sheet."); return
        sc = self.scene_
        if sc.block_edit:
            QMessageBox.information(self, "Delete sheet", "This tab is editing a block, not a sheet."); return
        r = QMessageBox.question(self, "Delete sheet",
                                 f"Delete sheet {sc.sheet.page:02d} and everything on it? This cannot be undone.")
        if r != QMessageBox.StandardButton.Yes:
            return
        i = self.tabs.currentIndex()
        self.props.attach(None)
        self.undo_group.removeStack(sc.undo)
        del self.project.sheets[sc.sheet.page]
        self.tabs.removeTab(i)
        self._renumbered(self.project.renumber_sheets())       # 4 becomes 3 ...
        self._extra_dirty = True
        self._title()

    def on_logo(self):
        from PySide6.QtCore import QByteArray, QBuffer, QIODevice
        from PySide6.QtGui import QImage
        path, _ = QFileDialog.getOpenFileName(self, "Title block image", "",
                                              "Images (*.png *.jpg *.jpeg *.bmp *.gif)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            QMessageBox.warning(self, "Title block image", "That file could not be read as an image."); return
        if max(img.width(), img.height()) > 1200:          # keep the project file small
            img = img.scaled(1200, 1200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        ba = QByteArray(); buf = QBuffer(ba); buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        self.project.assets["logo.png"] = bytes(ba)
        self.project.info["logo"] = "logo.png"
        self._refresh_all()
        self._extra_dirty = True
        self._title()

    def on_remove_logo(self):
        self.project.info.pop("logo", None)
        self.project.assets.pop("logo.png", None)
        self._refresh_all()
        self._extra_dirty = True
        self._title()

    def on_title_block(self):
        sc = self.scene_
        dlg = TitleBlockDialog(self, self.project.info, sc.sheet)
        if dlg.exec():
            info, name, lines = dlg.result_values()
            self.project.info.update(info)
            sc.sheet.title, sc.sheet.title_lines = name, lines
            self.tabs.setTabText(self.tabs.currentIndex(), self._tab_label(sc.sheet))
            self._refresh_all(deferred=True)
            self._extra_dirty = True
            self._title()

    # ---------------------------------------------------------------- files
    def _dirty(self):
        return self._extra_dirty or any(not sc.undo.isClean() for sc in self._scenes())

    def _confirm_discard(self):
        if not self._dirty():
            return True
        r = QMessageBox.question(self, "Unsaved changes", "Discard unsaved changes?")
        return r == QMessageBox.StandardButton.Yes

    def on_new(self):
        if self._confirm_discard():
            self._replace(default_project(), None)

    def on_open(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "", "Electro_qt project (*.eqt)")
        if path:
            from .resultdlg import BusyDialog
            busy = BusyDialog(self, "Opening project", os.path.basename(path))
            busy.begin(f"Reading {os.path.basename(path)}...")
            try:
                self._replace(load_project(path), path, busy.step)
            except Exception as ex:           # noqa: BLE001 - surface any load problem
                busy.close()
                QMessageBox.critical(self, "Open failed", str(ex))
            else:
                busy.close()

    def _replace(self, project, path, progress=None):
        new = MainWindow(project, path, progress)
        new.showMaximized()
        MainWindow._keep = getattr(MainWindow, "_keep", []) + [new]
        self._extra_dirty = False
        for sc in self._scenes():
            sc.undo.setClean()
        self.close()

    def on_save(self):
        if not self.path:
            return self.on_save_as()
        save_project(self.project, self.path)
        for sc in self._sheet_scenes():
            sc.undo.setClean()
        self._extra_dirty = False
        self._title()

    def on_save_as(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save project", "", "Electro_qt project (*.eqt)")
        if path:
            if not path.endswith(".eqt"):
                path += ".eqt"
            self.path = path
            self.on_save()

    def closeEvent(self, ev):
        if getattr(self, "_closing", False):
            ev.accept(); return
        self._flush_bursts()
        if not self.run_hook("shutdown", "pre", cancel=True):
            ev.ignore(); return
        self._closing = True
        ev.accept()
        self.run_hook("shutdown", "post")


ICON = os.path.join(os.path.dirname(__file__), "resources", "icon.png")


def _qt_messages_to_log():
    """Qt's own warnings / errors (shown on the terminal) also go to the log."""
    from PySide6.QtCore import qInstallMessageHandler, QtMsgType

    def handler(kind, ctx, msg):
        if kind in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            errlog.error(f"Qt: {msg}")
        print(msg, file=sys.stderr, flush=True)
    qInstallMessageHandler(handler)


def main(argv=None):
    app = QApplication(argv or sys.argv)
    app.setApplicationName("Electro_qt")
    app.setDesktopFileName("electro_qt")           # Linux: ties the window to the installed launcher and its icon
    if sys.platform == "win32":                    # own taskbar entry / icon instead of python's
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Electro_qt.app")
        except Exception:   # noqa: BLE001
            pass
    app.setWindowIcon(QIcon(ICON))
    errlog.setup(version=__version__)
    _qt_messages_to_log()
    from .. import prof
    if prof.ON:
        print(f"[profile] Electro_qt {__version__} (profiling on)", file=sys.stderr, flush=True)
    from .hooksui import run_startup_pre
    pre = run_startup_pre()                          # e.g. pull the block library from the network before it is read
    win = MainWindow()
    win.showMaximized()
    win.note_startup_pre(pre)
    win.start_update_check()
    win.run_hook("startup", "post")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

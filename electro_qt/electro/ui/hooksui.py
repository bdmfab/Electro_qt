"""Script events in the main window (the runner itself is electro/hooks.py)."""
from __future__ import annotations
from PySide6.QtCore import QSettings, QTimer, Qt
from PySide6.QtWidgets import QApplication, QMessageBox
from .. import hooks, profiles as pf, errlog, __version__


def load_cfg():
    try:
        return hooks.load_config(str(QSettings("Electro_qt", "Electro_qt").value("scripts") or ""))
    except Exception:        # noqa: BLE001 - settings are a convenience only
        return hooks.default_config()


def run_startup_pre():
    """Before the window exists (and so before the block library is read)."""
    cfg = load_cfg()
    if not hooks.configured(cfg, "startup", "pre"):
        return None
    r = hooks.run(cfg, "startup", "pre", version=__version__, profiles=pf.file_path())
    if not r.ok:
        QMessageBox.warning(None, "Startup script", f"{r.script}\n\n{r.output}")
    return r


class HooksMixin:
    LOG_MAX = 20000

    def _init_hooks(self):
        self._script_log = ""
        self._bursts = {}                                 # event -> QTimer while a burst of saves is pending
        self._hook_store()
        pf.before_write = lambda: self._burst_pre("profiles_save")
        pf.after_write = lambda: self._burst_touch("profiles_save")

    def _hook_store(self):
        self.store.before_write = lambda: self._burst_pre("library_save")
        self.store.after_write = lambda: self._burst_touch("library_save")

    def _hooks_on(self, event, phase):
        return hooks.configured(load_cfg(), event, phase)

    def _log(self, event, phase, r):
        import time
        head = f"[{time.strftime('%H:%M:%S')}] {hooks.LABELS.get(event, event)} / {phase}: {r.script}"
        self._script_log = (self._script_log + head + (f"  -> exit {r.code}" if not r.ok else "  -> ok") +
                            ("\n" + r.output if r.output else "") + "\n")[-self.LOG_MAX:]

    def note_startup_pre(self, r):
        """The Startup pre script ran before this window existed: put its result in the log and status bar."""
        if r is not None and r.ran:
            self._log("startup", "pre", r)
            last = r.output.splitlines()[-1] if r.output else ""
            self.statusBar().showMessage(f"Startup pre script {'finished' if r.ok else 'FAILED'}: {last}", 15000)

    def run_hook(self, event, phase, cancel=False):
        """Run the event's script. -> True to go on. On failure: a pre script with cancel=True stops the action
        (Shutdown asks first); anything else only warns."""
        cfg = load_cfg()
        if not hooks.configured(cfg, event, phase):
            return True
        self.statusBar().showMessage(f"Running {hooks.LABELS[event]} {phase} script...")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        QApplication.processEvents()
        try:
            r = hooks.run(cfg, event, phase, project=self.path or "", library=str(self.store.root or ""),
                          profiles=pf.file_path(), version=__version__)
        finally:
            QApplication.restoreOverrideCursor()
        self._log(event, phase, r)
        if not r.ok:
            errlog.error(f"Script failed: {event}/{phase} {r.script} (exit {r.code})\n{r.output}")
        if r.ok:
            self.statusBar().showMessage(f"{hooks.LABELS[event]} {phase} script finished.", 6000)
            return True
        box = QMessageBox(QMessageBox.Icon.Warning, "Script failed",
                          f"{hooks.LABELS[event]} ({phase}): {r.script}\n\n{r.output[:1500]}", parent=self)
        if cancel and phase == "pre" and event == "shutdown":
            box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            box.setText(box.text() + "\n\nClose anyway?")
            return box.exec() == QMessageBox.StandardButton.Yes
        box.exec()
        return not (cancel and phase == "pre")

    # library / profiles saves arrive in bursts (an import writes many files): one pre before the first write,
    # one post a second after the last
    def _burst_pre(self, event):
        if self._bursts.get(event) is None and not getattr(self, "_in_hook", False):
            self._bursts[event] = None
            t = QTimer(self); t.setSingleShot(True); t.setInterval(1000)
            t.timeout.connect(lambda e=event: self._burst_post(e))
            self._bursts[event] = t
            self._in_hook = True
            try:
                self.run_hook(event, "pre")               # a failing pre only warns here: the write is under way
            finally:
                self._in_hook = False

    def _burst_touch(self, event):
        t = self._bursts.get(event)
        if t is not None:
            t.start()

    def _burst_post(self, event):
        t = self._bursts.pop(event, None)
        if t is not None:
            t.stop()
            self.run_hook(event, "post")

    def _flush_bursts(self):
        for ev in list(self._bursts):
            self._burst_post(ev)

    def on_scripts(self):
        from .scriptsdlg import ScriptsDialog
        dlg = ScriptsDialog(self, load_cfg(), self._script_log)
        if dlg.exec():
            QSettings("Electro_qt", "Electro_qt").setValue("scripts", hooks.dump_config(dlg.result_config()))

    def on_error_log(self):
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QPlainTextEdit, QLabel, QDialogButtonBox
        dlg = QDialog(self)
        dlg.setWindowTitle("Error log")
        dlg.resize(900, 520)
        box = QPlainTextEdit(errlog.tail() or "(nothing logged)")
        box.setReadOnly(True)
        box.verticalScrollBar().setValue(box.verticalScrollBar().maximum())
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(dlg.reject)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"{errlog.path() or '(no log file could be opened)'}  - last 300 lines"))
        lay.addWidget(box, 1); lay.addWidget(bb)
        dlg.exec()

    def on_export_all(self):
        """Every export in the menu order, each as if chosen by hand. A step that raises does not stop the others:
        the errors are listed at the end."""
        import traceback
        steps = (("Wire list", lambda: self.on_export("wires")), ("Wire labels", lambda: self.on_export("labels")),
                 ("Bill of materials", lambda: self.on_export("bom")), ("PDF", lambda: self.on_export_pdf(True)),
                 ("DXF", lambda: self.on_export_dxf(True)))
        failed = []
        for name, step in steps:
            self.statusBar().showMessage(f"Export All: {name}...")
            try:
                step()
            except Exception as e:                        # noqa: BLE001 - report it, then do the next export
                errlog.exception(f"Export All: {name}")
                failed.append((name, f"{type(e).__name__}: {e}", traceback.format_exc()))
        if failed:
            box = QMessageBox(QMessageBox.Icon.Warning, "Export All",
                              "These exports stopped with an error:\n\n" + "\n".join(f"{n}: {m}" for n, m, _ in failed),
                              parent=self)
            box.setDetailedText("\n".join(f"--- {n}\n{t}" for n, _, t in failed))
            box.exec()
        else:
            self.statusBar().showMessage("Export All: finished (a step you cancelled was skipped).", 10000)

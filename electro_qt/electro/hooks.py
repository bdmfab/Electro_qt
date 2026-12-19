"""Run user Python scripts on events (Qt-free). Each event has a pre and a post script; a script is started as a
separate process:  <python> <script> <event> <phase> <project file>   with the same values (and more) in the
environment: ELECTRO_EVENT, ELECTRO_PHASE, ELECTRO_PROJECT, ELECTRO_LIBRARY, ELECTRO_PROFILES, ELECTRO_VERSION."""
from __future__ import annotations
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass

EVENTS = [("startup", "Startup"), ("shutdown", "Shutdown"), ("number_wires", "Number wires"),
          ("library_save", "Library save (block library)"), ("profiles_save", "Profiles save")]
LABELS = dict(EVENTS)
DEFAULT_TIMEOUT = 60


@dataclass
class Result:
    ran: bool = False          # a script was configured and started
    ok: bool = True            # it finished with exit code 0 (True when nothing ran)
    code: int = 0
    output: str = ""           # stdout + stderr (or why it could not be started)
    script: str = ""


def default_config():
    return {"enabled": True, "python": "", "timeout": DEFAULT_TIMEOUT, "events": {}}


def load_config(text):
    cfg = default_config()
    try:
        d = json.loads(text or "{}")
        if isinstance(d, dict):
            cfg.update({k: d[k] for k in cfg if k in d})
    except (ValueError, TypeError):
        pass
    if not isinstance(cfg["events"], dict):
        cfg["events"] = {}
    return cfg


def dump_config(cfg):
    return json.dumps(cfg)


def script_for(cfg, event, phase):
    return str((cfg.get("events", {}).get(event, {}) or {}).get(phase, "") or "").strip()


def configured(cfg, event, phase):
    return bool(cfg.get("enabled", True)) and bool(script_for(cfg, event, phase))


def python_exe(cfg):
    """The interpreter that runs the scripts: the configured one, else python3 / python on the PATH. (The packaged
    app cannot use its own interpreter.)"""
    p = str(cfg.get("python", "") or "").strip()
    if p:
        return p
    for name in (("python", "py", "python3") if sys.platform == "win32" else ("python3", "python")):
        found = shutil.which(name)
        if found:
            return found
    return "" if getattr(sys, "frozen", False) else sys.executable


def run(cfg, event, phase, project="", library="", profiles="", version=""):
    """Run the configured script for event/phase (see module doc). Never raises."""
    script = script_for(cfg, event, phase)
    if not configured(cfg, event, phase):
        return Result()
    exe = python_exe(cfg)
    if not exe:
        return Result(True, False, -1, "No Python interpreter found: set one in File > Scripts...", script)
    if not os.path.isfile(script):
        return Result(True, False, -1, f"Script not found: {script}", script)
    env = dict(os.environ, ELECTRO_EVENT=event, ELECTRO_PHASE=phase, ELECTRO_PROJECT=project or "",
               ELECTRO_LIBRARY=library or "", ELECTRO_PROFILES=profiles or "", ELECTRO_VERSION=version)
    kw = {}
    if sys.platform == "win32":
        kw["creationflags"] = 0x08000000                    # CREATE_NO_WINDOW
    try:
        cp = subprocess.run([exe, script, event, phase, project or ""], capture_output=True, text=True,
                            timeout=max(1, int(cfg.get("timeout", DEFAULT_TIMEOUT) or DEFAULT_TIMEOUT)),
                            cwd=os.path.dirname(os.path.abspath(script)), env=env, errors="replace", **kw)
    except subprocess.TimeoutExpired:
        return Result(True, False, -1, f"Timed out after {cfg.get('timeout', DEFAULT_TIMEOUT)} s", script)
    except OSError as e:
        return Result(True, False, -1, f"Could not start {exe}: {e}", script)
    out = (cp.stdout or "") + (("\n" if cp.stdout else "") + cp.stderr if cp.stderr else "")
    return Result(True, cp.returncode == 0, cp.returncode, out.strip(), script)

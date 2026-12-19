"""Error log (Qt-free): errors, uncaught exceptions and Qt warnings go to electro_qt.log in the folder the program
was started from (the home folder if that cannot be written). 1 MB, one older copy kept."""
from __future__ import annotations
import logging
import logging.handlers
import os
import platform
import sys
import threading
import traceback

NAME = "electro_qt.log"
_log = logging.getLogger("electro_qt")
_path = ""


def path() -> str:
    return _path


def setup(folder=None, version=""):
    """Start logging; -> the log file path ('' if no file could be opened). Safe to call twice."""
    global _path
    if _log.handlers:
        return _path
    _log.setLevel(logging.INFO)
    for d in ([folder] if folder else [os.getcwd(), os.path.expanduser("~")]):
        try:
            p = os.path.join(d, NAME)
            h = logging.handlers.RotatingFileHandler(p, maxBytes=1_000_000, backupCount=1, encoding="utf-8")
        except OSError:
            continue
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        _log.addHandler(h)
        _path = p
        break
    _log.info("---- Electro_qt %s, Python %s, %s", version, platform.python_version(), platform.platform())
    sys.excepthook = _excepthook
    threading.excepthook = lambda a: _log.error("Uncaught exception in a thread:\n%s", "".join(
        traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    return _path


def _excepthook(tp, val, tb):
    _log.error("Uncaught exception:\n%s", "".join(traceback.format_exception(tp, val, tb)))
    sys.__excepthook__(tp, val, tb)                      # still print it in the terminal


def info(msg):
    _log.info(msg)


def error(msg):
    _log.error(msg)


def exception(context):
    """Log the exception being handled, with its traceback."""
    _log.error("%s\n%s", context, traceback.format_exc())


def tail(lines=300) -> str:
    try:
        with open(_path, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except OSError:
        return ""

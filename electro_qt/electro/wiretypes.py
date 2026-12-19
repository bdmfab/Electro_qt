"""Wire types (MTW, THHN ...) offered in the Wires dialog. One list for every project, kept in a small text file
next to the profiles file (one type per line). Qt-free."""
from __future__ import annotations
import os
from . import profiles as pf

FILE = ".electro_wire_types.txt"
DEFAULT = ["MTW", "THHN", "UL1007", "UL1015", "UL3173"]


def file_path(folder=None):
    f = pf._folder if folder is None else folder
    return os.path.join(f or os.getcwd(), FILE)


def load(folder=None):
    """The saved list, or the five standard types when there is no file yet."""
    try:
        with open(file_path(folder), encoding="utf-8") as f:
            out = [x.strip() for x in f if x.strip()]
        return out or list(DEFAULT)
    except OSError:
        return list(DEFAULT)


def _write(names, folder):
    try:
        with open(file_path(folder), "w", encoding="utf-8") as f:
            f.write("\n".join(names) + "\n")
        return True
    except OSError:
        return False


def add(names, folder=None):
    """Add types that are not in the list yet (case-insensitive). -> True when the file changed."""
    cur = load(folder)
    have = {x.lower() for x in cur}
    new = []
    for n in names:
        n = n.strip()
        if n and n.lower() not in have:
            have.add(n.lower()); new.append(n)
    return bool(new) and _write(cur + new, folder)


def remove(name, folder=None):
    return _write([x for x in load(folder) if x.lower() != name.strip().lower()], folder)

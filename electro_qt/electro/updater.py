"""Update check and update from the project's GitHub releases (Qt-free).

check:  the newest release's tag is compared with the running version.
apply:  the release zip is unpacked over the program folder - only the program's own folders / files (electro/, docs/,
        packaging/, tests/, run_electro.py, requirements.txt, pyproject.toml, README.md). blocks/, .venv/, logs and
        project files are never touched. The files that are replaced are first saved to update_backup_<version>.zip."""
from __future__ import annotations
import json
import os
import re
import urllib.request
import zipfile

REPO = "bdmfab/Electro_qt"
API = "https://api.github.com/repos/{repo}/releases/latest"
KEEP_DIRS = ("electro/", "docs/", "packaging/", "tests/")
KEEP_FILES = ("run_electro.py", "requirements.txt", "pyproject.toml", "README.md")


def parse_version(text):
    """'v0.33.1' / '0.33.1-beta' -> (0, 33, 1); () when there are no numbers."""
    mt = re.search(r"(\d+(?:\.\d+)*)", str(text or ""))
    return tuple(int(x) for x in mt.group(1).split(".")) if mt else ()


def is_newer(latest, current):
    a, b = parse_version(latest), parse_version(current)
    n = max(len(a), len(b))
    return bool(a) and a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def _get(url, timeout):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "Electro_qt"})
    return urllib.request.urlopen(req, timeout=timeout)


def latest_release(repo=REPO, timeout=6):
    """{'version', 'tag', 'notes', 'page', 'zip_url', 'zip_name'} of the newest release, or None (offline, private
    repository, no releases: all silent)."""
    try:
        with _get(API.format(repo=repo), timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
    except Exception:       # noqa: BLE001 - an update check must never get in the way
        return None
    if not isinstance(d, dict) or not d.get("tag_name"):
        return None
    zips = [a for a in d.get("assets") or [] if str(a.get("name", "")).lower().endswith(".zip")]
    pick = next((a for a in zips if "electro" in a["name"].lower()), zips[0] if zips else None)
    return {"version": ".".join(map(str, parse_version(d["tag_name"]))), "tag": d["tag_name"],
            "notes": d.get("body") or "", "page": d.get("html_url", ""),
            "zip_url": pick["browser_download_url"] if pick else d.get("zipball_url", ""),
            "zip_name": pick["name"] if pick else "source.zip"}


def download(url, dest, progress=None, timeout=30):
    """Download url to dest. progress(done_bytes, total_bytes) is called as it goes. -> dest."""
    with _get(url, timeout) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    return dest


def _prefix(names):
    """The folder inside the zip that holds the program (the one with electro/__init__.py), e.g. '' , 'Electro_qt-1a2b/'
    or 'Electro_qt-1a2b/electro_qt/' (a repository that keeps the program in a sub-folder). None if there is none."""
    marker = "electro/__init__.py"
    found = [n[:-len(marker)] for n in names if n == marker or n.endswith("/" + marker)]
    return min(found, key=len) if found else None


def _members(z):
    """[(zip name, path inside the program folder)] for the files to install: only the program's own folders and
    files, found under the folder that holds electro/__init__.py."""
    names = [n for n in z.namelist() if not n.endswith("/")]
    pre = _prefix(names)
    if pre is None:
        return []
    out = []
    for n in names:
        if not n.startswith(pre):
            continue
        rel = n[len(pre):]
        if (rel.startswith(KEEP_DIRS) or rel in KEEP_FILES) and "__pycache__" not in rel and ".." not in rel.split("/"):
            out.append((n, rel))
    return out


def zip_version(path):
    """The program version inside an update zip, or '' when it is not an Electro_qt zip."""
    try:
        with zipfile.ZipFile(path) as z:
            for n, rel in _members(z):
                if rel == "electro/__init__.py":
                    mt = re.search(r'__version__\s*=\s*"([^"]+)"', z.read(n).decode("utf-8", "replace"))
                    return mt.group(1) if mt else ""
    except (OSError, zipfile.BadZipFile):
        pass
    return ""


def apply_zip(path, root, current_version):
    """Unpack the update zip over `root`. -> (files written, backup zip path). Raises ValueError for a zip that is not
    an Electro_qt release."""
    if not zip_version(path):
        raise ValueError("This is not an Electro_qt release zip (no electro/__init__.py).")
    root = os.path.abspath(root)
    with zipfile.ZipFile(path) as z:
        members = _members(z)
        backup = os.path.join(root, f"update_backup_{current_version}.zip")
        with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as b:
            for _, rel in members:
                p = os.path.join(root, *rel.split("/"))
                if os.path.isfile(p):
                    b.write(p, rel)
        n = 0
        for name, rel in members:
            dst = os.path.abspath(os.path.join(root, *rel.split("/")))
            if not dst.startswith(root + os.sep):
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with z.open(name) as src, open(dst, "wb") as out:
                out.write(src.read())
            n += 1
    return n, backup

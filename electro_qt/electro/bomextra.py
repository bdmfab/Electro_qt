"""Extra bill-of-materials lines (Qt-free): boxed BOM markers placed on sheets (m.BomItem) and the project's
addendum table (m.BomExtra). The BOM report adds these after the placed parts."""
from __future__ import annotations
from . import model as m
from .geometry import leaves
from .templates import zone_of


def qty_text(qty, unit=""):
    """10 -> '10', 2.5 -> '2.5'; with a unit '10 ft'."""
    q = f"{qty:g}"
    return f"{q} {unit}".strip()


def label(pn, qty, unit=""):
    """The text on a marker: '#Q7555-1 10 ft' (a part number already starting with # keeps it)."""
    pn = pn.strip()
    return f"{pn if pn.startswith('#') else '#' + pn}  {qty_text(qty, unit)}".strip()


def items(project):
    """[(sheet, BomItem)] in page order."""
    out = []
    for pg in sorted(project.sheets):
        sh = project.sheets[pg]
        for e in leaves(sh.entities):
            if isinstance(e, m.BomItem):
                out.append((sh, e))
    return out


def known(project):
    """{part number: BomItem-like dict} for the pick list in the marker dialog: every part number already used by
    a marker or in the addendum table, with the details last entered for it."""
    out = {}
    for x in project.addendum:
        if x.pn.strip():
            out[x.pn.strip()] = dict(mfr=x.mfr, desc=x.desc, link=x.link, qty=x.qty, unit=x.unit)
    for _sh, e in items(project):
        if e.pn.strip():
            out[e.pn.strip()] = dict(mfr=e.mfr, desc=e.desc, link=e.link, qty=e.qty, unit=e.unit)
    return out


def _key(pn, mfr, unit):
    return (pn.strip().lower(), mfr.strip().lower(), unit.strip().lower())


def rows(project):
    """-> [dict(pn, mfr, desc, link, qty, unit, where, kind)] ready for the BOM: each marker is its own line unless
    it is set to combine (then markers with the same part number, manufacturer and unit are added up, and
    addendum rows of that key join them); addendum rows are otherwise lines of their own."""
    out, groups = [], {}
    for sh, e in items(project):
        where = f"{sh.page:02d}/{zone_of(sh, e.x, e.y):02d}"
        if e.combine:
            g = groups.get(_key(e.pn, e.mfr, e.unit))
            if g is None:
                g = groups[_key(e.pn, e.mfr, e.unit)] = dict(pn=e.pn, mfr=e.mfr, desc=e.desc, link=e.link, qty=0.0,
                                                             unit=e.unit, where=[], kind="BOM item")
                out.append(g)
            g["qty"] += e.qty
            g["where"].append(where)
            g["desc"] = g["desc"] or e.desc
            g["link"] = g["link"] or e.link
        else:
            out.append(dict(pn=e.pn, mfr=e.mfr, desc=e.desc, link=e.link, qty=e.qty, unit=e.unit,
                            where=[where], kind="BOM item"))
    for x in project.addendum:
        g = groups.get(_key(x.pn, x.mfr, x.unit))
        if g is not None:
            g["qty"] += x.qty
            if x.note:
                g["where"].append(x.note)
            g["desc"] = g["desc"] or x.desc
            g["link"] = g["link"] or x.link
        else:
            out.append(dict(pn=x.pn, mfr=x.mfr, desc=x.desc, link=x.link, qty=x.qty, unit=x.unit,
                            where=[x.note] if x.note else [], kind="Addendum"))
    out.sort(key=lambda r: (r["pn"] == "", r["pn"].lower()))
    return out

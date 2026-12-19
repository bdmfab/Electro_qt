"""Wire list, wire labels and bill of materials (Qt-free, CSV)."""
from __future__ import annotations
import csv
import math
from . import model as m
from . import blocks as bk
from . import numbering as nb
from . import wires
from .geometry import leaves

WIRE_HEADER = ["Wire", "Layer", "Page", "Zone", "From", "To", "Other connections", "Length (in)", "Number mode", "Size", "Type", "Size/Type from"]
LABEL_HEADER = ["LabelText"]
BOM_BASE = ["Item", "Qty", "Part number", "Manufacturer", "Description", "Block", "Tags", "Hyperlink"]


def _terminals(project, sheet, nets):
    """{net.index: ["TAG:terminal", ...]} ordered left to right, top to bottom."""
    found = {n.index: [] for n in nets}
    for r in leaves(sheet.entities):
        if not isinstance(r, m.BlockRef):
            continue
        blk = project.blocks.get(r.block)
        if blk is None:
            continue
        for i, (slot, (x, y)) in enumerate(bk.block_slots(blk, r)):
            n = nb._net_at(nets, (x, y))
            if n is not None:
                term = bk.slot_name(r, i, slot)
                found[n.index].append((round(x, 3), -round(y, 3), f"{r.tag or r.block}:{term}" if term else (r.tag or r.block)))
    return {k: [t for _, _, t in sorted(v)] for k, v in found.items()}


def _net_rows(project):
    """One dict per numbered net on every sheet, pages in order."""
    rows = []
    ov = nb.wire_overrides(project)
    for pg in sorted(project.sheets):
        sh = project.sheets[pg]
        nets = nb.build_nets(project, sh)
        terms = _terminals(project, sh, nets)
        for n in nets:
            nums = [l.number for l in n.lines if l.number is not None and l.number.value]
            if not nums:
                continue
            rows.append({"wire": nums[0].value, "mode": nums[0].mode, "layer": n.layer, "page": pg,
                         "zone": bk.zone_text(sh, *n.anchor), "terms": terms[n.index], "anchor": n.anchor,
                         "size": wires.effective(project.layers[n.layer], nb.net_override(n, ov))[0]
                         if n.layer in project.layers else "",
                         "type": wires.effective(project.layers[n.layer], nb.net_override(n, ov))[1]
                         if n.layer in project.layers else "",
                         "from": "wire" if any(nb.net_override(n, ov)) else "layer",
                         "length": sum(math.hypot(l.x2 - l.x1, l.y2 - l.y1) for l in n.lines)})
    rows.sort(key=lambda r: (r["page"], r["zone"], r["wire"]))
    return rows


SUBTOTAL, TOTAL = "Subtotal", "Total"


def wire_list(project, grouped=True):
    """One row per wire. grouped: sorted by size, then type, then sheet, with a Subtotal row (wires, length) after
    each size / type and a Total row at the end."""
    rows = _net_rows(project)
    if grouped:
        rows.sort(key=lambda r: (r["size"] == "", r["size"].lower(), r["type"] == "", r["type"].lower(), r["page"],
                                 r["zone"], r["wire"]))
    out, group, key = [], [], None

    def flush():
        if group:
            n, ln = len(group), sum(r["length"] for r in group)
            label = "  ".join(x for x in key if x) or "(no size / type)"
            out.append([SUBTOTAL, label, "", "", f"{n} wire(s)", "", "", f"{ln:.2f}", "", key[0], key[1], ""])
    for r in rows:
        k = (r["size"], r["type"])
        if grouped and k != key:
            flush(); group.clear(); key = k
        group.append(r)
        t = r["terms"]
        out.append([r["wire"], r["layer"], f"{r['page']:02d}", r["zone"], t[0] if t else "",
                    t[1] if len(t) > 1 else "", " ; ".join(t[2:]), f"{r['length']:.2f}", r["mode"], r["size"], r["type"],
                    r["from"]])
    if grouped and rows:
        flush()
        out.append([TOTAL, "", "", "", f"{len(rows)} wire(s)", "", "", f"{sum(r['length'] for r in rows):.2f}", "", "", "", ""])
    return out


def wire_labels(project):
    """Label printer file: one column, every wire number twice (one label for each end)."""
    out = []
    for r in _net_rows(project):
        out += [[r["wire"]], [r["wire"]]]
    return out


def bom(project):
    """-> (header, rows). Placed blocks grouped by part number + manufacturer + description,
    using each part's own overrides. Extra block data fields become extra columns."""
    groups = {}
    keys = []
    for pg in sorted(project.sheets):
        for r in leaves(project.sheets[pg].entities):
            if not isinstance(r, m.BlockRef):
                continue
            blk = project.blocks.get(r.block)
            if blk is None or blk.connector or blk.exclude_bom or r.props.get("exclude_bom") == "1":   # off-page connectors / excluded parts are not in the BOM
                continue
            pn = r.props.get("part_number", blk.part_number)
            mf = r.props.get("manufacturer", blk.manufacturer)
            ds = r.props.get("description", blk.description)
            g = groups.setdefault((pn, mf, ds, blk.name), {"tags": [], "data": dict(blk.data), "link": ""})
            g["tags"].append(r.tag)
            g["link"] = g["link"] or r.props.get("hyperlink", blk.hyperlink)       # the part's own link, else the block's
            for k in blk.data:
                if k not in keys:
                    keys.append(k)
    from .panel import layout_parts
    for name, qty in layout_parts(project).items():                  # terminal blocks etc.: only on the panel layout
        blk = project.blocks[name]
        g = groups.setdefault((blk.part_number, blk.manufacturer, blk.description, name), {"tags": [], "data": dict(blk.data), "link": blk.hyperlink})
        g["tags"].extend([""] * qty)
        for k in blk.data:
            if k not in keys:
                keys.append(k)
    header = BOM_BASE + keys
    rows = []
    for i, ((pn, mf, ds, name), g) in enumerate(sorted(groups.items(), key=lambda kv: (kv[0][0] == "", kv[0][0], kv[0][3])), 1):
        tags = sorted(t for t in g["tags"] if t)
        rows.append([i, len(g["tags"]), pn, mf, ds, name, ", ".join(tags), g["link"]] +
                    [g["data"].get(k, "") for k in keys])
    from . import bomextra                                          # bulk items / addendum: after the placed parts
    for x in bomextra.rows(project):
        q = x["qty"]
        qty = bomextra.qty_text(q, x["unit"]) if x["unit"] else (int(q) if float(q).is_integer() else q)
        rows.append([len(rows) + 1, qty, x["pn"], x["mfr"], x["desc"], x["kind"], ", ".join(x["where"]),
                     x["link"]] + [""] * len(keys))
    return header, rows


def qty_value(q) -> float:
    """The number in a BOM Qty cell: 5, "5", or "5 ea" / "15 ft" (a quantity with its unit)."""
    import re
    mt = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(q))
    return float(mt.group(1)) if mt else 0.0


def bom_missing_part_numbers(rows):
    """[(block name, quantity, tags)] BOM rows without a part number."""
    return [(r[5], r[1], r[6]) for r in rows if not str(r[2]).strip()]


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:     # BOM so Excel reads UTF-8
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)

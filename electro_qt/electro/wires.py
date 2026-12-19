"""Wire sets (Qt-free). A wire set is what the W tool draws: one wire, or 2-4 parallel wires (L1 L2 L3 PE),
each on its own layer, with a numbering scheme. The Wires dialog edits the sets; the layers they use are
created and kept in step from here, so wire layers are never edited in the Layers dialog."""
from __future__ import annotations
from . import model as m

AC_SETS = "<phase_incident><L|T><phase>"


def scheme_of(preset) -> str:
    return preset.scheme or AC_SETS


def has_quantity(scheme: str) -> bool:
    """AC schemes (they use the phase) draw several wires at once; the others draw one."""
    return "<phase" in (scheme or "")


def layer_for(preset, i) -> m.Layer:
    """The layer wire i of the set should be."""
    num = bool(preset.numbered[i])
    return m.Layer(preset.layers[i], preset.colors[i], "wire", num, scheme_of(preset) if num else "",
                   preset.linetypes[i], preset.weights[i], preset.labels[i], preset.sizes[i], preset.size_units[i],
                   preset.types[i], bool(preset.show_sizes[i]), bool(preset.show_types[i]))


def sync_layers(project, presets=None):
    """Create / update the wire layers of every set (colour, line type, weight, scheme, phase)."""
    for p in (presets if presets is not None else project.multiline_presets).values():
        for i in range(len(p.layers)):
            project.layers[p.layers[i]] = layer_for(p, i)


def adopt_wire_layers(project) -> int:
    """Wire layers that no set uses (older files, DXF imports) become one-wire sets, so every wire layer can
    be edited in the Wires dialog. Nothing in the drawing changes."""
    owned = {n for p in project.multiline_presets.values() for n in p.layers}
    n = 0
    for name, lay in list(project.layers.items()):
        if lay.kind != "wire" or name in owned:
            continue
        key, k = name, 2
        while key in project.multiline_presets:
            key = f"{name} ({k})"; k += 1
        project.multiline_presets[key] = m.MultilinePreset(
            key, [name], 0.0, [lay.color], [lay.phase or name], lay.scheme or "", [lay.linetype],
            [lay.lineweight], [lay.numbered], [lay.wire_size], [lay.size_unit], [lay.wire_type],
            [lay.show_size], [lay.show_type])
        n += 1
    return n


def apply_sets(project, new_sets, used_layers):
    """Install the edited sets: write their layers, drop the layers of removed wires that nothing is drawn on.
    -> (layers kept although no longer in a set, because they have drawing objects on them)."""
    old_names = {n for p in project.multiline_presets.values() for n in p.layers}
    project.multiline_presets = dict(new_sets)
    sync_layers(project)
    keep = []
    now = {n for p in new_sets.values() for n in p.layers}
    for n in old_names - now:
        if n in project.layers and project.layers[n].kind == "wire":
            if n in used_layers:
                keep.append(n)
            else:
                del project.layers[n]
    return keep


def effective(lay, ovr=None):
    """(size text with unit, type) of a wire: its own values (ovr = (size, unit, type), blanks = not set) else the
    layer's defaults."""
    size, unit, typ = lay.wire_size, lay.size_unit, lay.wire_type
    if ovr:
        if ovr[0]:
            size, unit = ovr[0], ovr[1]
        if ovr[2]:
            typ = ovr[2]
    return f"{size.strip()} {unit}".strip(), typ.strip()


def note_text(lay, ovr=None) -> str:
    """The text printed under a wire: size (with its unit) and / or type, on one line, as the layer asks."""
    size, typ = effective(lay, ovr)
    parts = []
    if lay.show_size and size:
        parts.append(size)
    if lay.show_type and typ:
        parts.append(typ)
    return "  ".join(parts)

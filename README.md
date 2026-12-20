# Electro_qt (early canvas)
    pip install PySide6      (Linux: sudo apt install libxcb-cursor0)
    python run_electro.py
Tools: V select, L line, R rect, C circle, D dot, T text, X trim, F fillet, H chamfer.
After a command finishes you are back in Select. Right-click empty space, Space or Enter repeats the last command.
Space = Enter everywhere (commits a typed length / radius). Esc cancels.
Fillet/Chamfer work on lines and rectangle edges (a rectangle becomes four lines). Click the part of each line to keep. Type a value + Enter/Space to change the radius; chamfer takes "0.25" or "0.25,0.4" (distance on 1st line, 2nd line).
Layers... (Ctrl+L): user-made; tick "Wire layer" to get the numbering options.
Grid is centred on the row lines; View > Grid divisions sets lines between rows (default 1).
F7 grid, F8 ortho, F9 grid snap, F3 object snap. Wheel zoom, middle-drag pan, Home = fit.
Tests: python -m pytest tests

Right-click menu (in Select): on an item or on blank space while something is selected.
  Group (2+ selected), Ungroup, Resize (one group selected), Delete, Repeat <last command>.
  Right-click blank space with nothing selected still repeats the last command.
Resize: four grips at the middle of each side; drag one to move that side perpendicular to itself.
  Neighbouring lines stretch, corner arcs keep their radius, snaps to grid, each drag is one undo step.
  Esc / Enter / Space / right-click / click away finishes.

Align (right-click with 2+ selected > Align): left, right, top, bottom, center, middle; Distribute needs 3+.
Multiline (M): parallel wires, one layer each from the active preset (default 3ph+PE = L1 brown, L2 orange,
  L3 yellow, PE green). Presets...: edit layers/spacing. Missing layers are offered for creation.
Text: font / height / color on the second toolbar; right-click selected text > Text properties...
Layers: color (incl. brown, orange) and line weight (Default = the original look). View > Background.


## Title block, sheets, editing, color standards
- **Sheets**: one tab per sheet (Sheet menu: add from template, delete, Title block...). Templates are 11x17 landscape, 1-column (zones 00-24) or 2-column (00-49), built from the sample DXFs (hexagon zone ruler, JOB / DRAWN / DATE / TITLE 1-4 / PAGE n OF m). The logo box is left empty.
- **Grid** now sits on the true row centres (y = 9.45 - 0.35*i), x origin 0.
- **Copy / Cut / Paste** (Ctrl+C/X/V, clipboard shared across sheets; paste = click to place with ghost), **Rotate** (Ctrl+R / Ctrl+Shift+R / custom; rectangles 90 deg only), **Mirror** (Ctrl+M left-right, Ctrl+Shift+M top-bottom). All also in the right-click menu.
- **Color standards** (toolbar combo + Standards...): named by you (defaults 480 VAC, 240 VAC, 120 VAC). Each wire has label, layer and color. Pick one and use Multiline (M); layers are created automatically.

## Version 0.6.0 additions
- **Help > About** shows the version (`electro.__version__`).
- **Properties panel** (docked right): layer, color override (By layer or any palette color), line-weight override, and for text: font, height, justification. Works on groups (applies to children); mixed values show "varies". One undo step per change. Moving a line to/from a numbered wire layer adds/removes its wire-number slot.
- **Text justification**: left / center / right (toolbar for new text, panel for existing).
- **Array** (Edit > Array..., Ctrl+Shift+A, right-click): linear (rows x columns, spacing) or polar (count, fill angle, center, rotate copies). Optional: increment the trailing number in text per copy with a step (`TB09` -> `TB10`). Wire numbers are not touched.
- On hold pending discussion: text styles, rich multiline text, line/circle grips.

## Text styles and grips (0.6.x)
- **Text styles** (toolbar dropdown + Styles...): named font / height / color / justification, "Default" = the old settings. New text uses the dropdown style; the Properties panel assigns a style to selected text (replacing the old per-text font/height controls). Editing a style updates every text using it (undo history is cleared when that happens); deleting a style moves its text to Default. These are for simple text; rich multiline text will be a separate object.
- **Line grips**: select a line and the whole joined run shows a mid grip on every segment and an end grip on each open end only. Dragging a mid grip moves that segment perpendicular to itself and the joined segments stretch to follow (vertical-horizontal-vertical works). Dragging an end uses snap/ortho. Esc cancels a drag.
- **Circle**: one grip at the bottom sets the radius; Radius is also in the Properties panel.

## 0.6.x notes
- Toolbar: Standards... / Styles... buttons sit left of their dropdowns.
- Text justification now applies to every line of a multi-line text (text is drawn as a path), with the anchor at the block's left edge / middle / right edge.
- Clicking an object no longer nudges it: it must be held 300 ms before it can be dragged (CLICK_DELAY in scene.py). Box-select from blank space is not delayed.
- Sheet > Title block image... places a picture (PNG/JPG, kept inside the project, scaled to fit) in the logo box on every sheet; Remove title block image clears it.
- App icon: electro/ui/resources/icon.png (also icon.ico for packaging).

## Blocks and library (0.7.0)
- **Slot tool (S)**: while drawing a part, click each place a wire lands and name the terminal (names count up: 1, 2, ...). Double-click a slot to rename it.
- **Make block** (Ctrl+B / right-click): select the drawing + its slots, give name, description, part number, manufacturer, hyperlink, tag prefix, poles, wire-number increment, letter rule, and which label lines to stack beside it ({description}, #{part}, {tag}). Rectangles are exploded into lines so blocks can rotate. The selection is replaced by one instance. Field codes in block text: {tag} {description} {part} {part_label} {manufacturer}.
- **Library dock** (left): Place (or double-click), Data..., Delete, Import/Export a `.eqlib` file to reuse parts in other projects.
- **Placing**: click to drop; Ctrl+R / Ctrl+M turn / flip the ghost first. Wire-layer lines running through the block's slots are trimmed to the slots (multi-pole blocks trim every wire at once). Wire ends snap to slots.
- **Device tags** = prefix + page + zone, then A, B... if taken. Edit in Properties (a typed tag is kept as manual). Sheet > Update device tags... recomputes automatic ones.
- Not yet: rubber-banding wires when a block moves, wire numbering, per-instance terminal text editing, bundle-aware pole matching.

## 0.7.1: editing placed parts
- Stacked label now sits ABOVE the part by default (tag nearest the part, description on top). Library > Data... switches it to the right side and chooses the lines; this rebuilds the label text of that block.
- **Double-click a placed part** (or right-click > Part properties..., or the button in Properties) to edit that one part: description (starts as the block's), part number, manufacturer, tag, which label lines show, and each terminal name. Edits are per part and undoable.
- **Tag > Pick...** opens a table of every placed block; choosing one copies its tag (e.g. a contact takes its coil's tag). A tag you type or pick is manual and survives Update device tags.
- **Pair numbering...** fills terminals as pairs (13/14, 23/24 ... or 1/2, 3/4 ...); every cell stays editable.
- Update device tags lists tags used more than once as a warning (expected for a coil and its contacts).

## 0.7.2
- **Tag letters**: A, B ... are added only when another AUTOMATIC tag has the same prefix, page and zone (same row). A typed or picked tag never forces a letter on the coil.
- **Linked tags**: Pick... in Part properties links the part to the chosen block. Sheet > Update device tags... recomputes the coil's tag from its new position and the linked parts follow; typing a different tag breaks the link. Links to deleted blocks are reported.
- **Library folders**: the library dock is a tree. New folder / Rename / Delete folder (blocks move up a level); Data... or Make block choose the folder.
- **Copy (rename)...**: duplicates a block definition under a new name into any folder (placed parts keep the original).
- **Import / Export** (.eqlib): import into the selected folder (name clashes are renamed "Name (2)"); export one block, one folder (with sub-folders and empty folders), or the whole library.

## 0.7.3: shared block library on disk
- The library is the folder **`blocks`** next to `run_electro.py` (created on first start). One `.eqblock` XML file per block; sub-folders are library folders. Library > Library folder... points it somewhere else (e.g. a network drive); "Use the default library folder" goes back. The choice is remembered per user.
- The library dock shows that folder. Make block saves the new block there (in the folder you choose) and in the project. Placing a block copies its definition into the project, so project files still open without the library. "This project only" lists blocks that are not in the library (e.g. from a DXF import): right-click > Save to shared library...
- Data..., Copy (rename)..., Delete, New/Rename/Delete folder, Import/Export (.eqlib) all act on the library files. Data... also updates this project's copy.
- Library > Update project blocks from library... replaces a project's copies with the library versions (placed parts change). Reload library re-reads the folder; unreadable files are listed and never deleted.

## 0.8.0: wire numbering
- Slot terminal names now print BELOW each slot.
- **Mark wire** (right-click a wire): the start of numbering, with a start incident (AC schemes default to 1, others 0). An orange diamond shows it. **Clear wire mark** removes it.
- **Sheet > Update wire numbers (F5)** numbers every wire reachable from a mark, on all sheets, as one undo step per sheet. Numbers are drawn beside the middle of each wire (above horizontal, left of vertical); orange = override/locked.
- **Wire number...** (right-click): Automatic / Override (your number, sequence continues) / Locked. Applies to the whole wire (every connected segment).
- **What is one wire**: lines on the same layer that touch end to end, end on the side of another line, or cross at a solid dot (a plain crossing is NOT connected). Different layers never join. Blocks separate wires; slots are taken in pairs (1-2, 3-4...), each pair is one pole that passes the run on.
- **Number rules**: per layer scheme with <page> <zone> <col> <incident> <L|T> <phase>. Page/zone come from the wire's LEFT end. <incident> = start + number of +1 blocks passed outward from the mark. <L|T> is T when the wire touches a block whose letter rule is "motor". <phase> is the layer's phase (L1 -> 1). PE and un-numbered layers are skipped. Lead-zero suppression is a project flag.
- **Warnings** (never errors): wires not reached from a mark, duplicate numbers, two routes giving different numbers, incident above 9. Gotos, wire list and label export come next.

## 0.8.1
- Library: Data and Copy buttons removed (right-click menu keeps them; Delete is in the block and folder menus and on the Del key). Panel minimum width halved.
- Toolbar widths: layer box +50%, Standards -20%, Styles -30% (constants at the top of ui/main.py).
- **Explode block** (right-click / Edit > Explode block, Ctrl+Shift+X): the part becomes plain drawing objects (text frozen, hidden lines dropped) plus slot marks, so it can be edited and made into a block again.
- **Block origin**: Make block asks for the origin: a slot (the first by default), the selection centre, or "Pick a point on the drawing...". The origin lands on the cursor when the block is placed.
- **Letter rules** (Sheet > Letter rules...): name, pattern (e.g. <L|T>), result if true, result if false. A block's Letter rule is chosen from this list; wire numbering uses the table instead of the fixed motor rule (default row: motor <L|T> T L).

## 0.8.2: hops, dots, auto-trim
- Crossing wires: the more vertical wire hops over the other, drawn on screen only. A solid dot on the crossing connects instead.
- Right-click a crossing: "Connect wires here (dot)" or "Hop (remove connection dot)".
- A wire end landing on the side of a same-layer wire (or 3+ ends meeting) gets an automatic dot (graphical).
- Multiline: each wire's first segment is trimmed back to start at its own-layer bus (L2 starts at the L2 line, L3 at the L3 line); a wire already starting on its bus is untouched.

## 0.8.3: global incident, scheme builder
- New scheme part `<g_incident>`: a global count 1, 2, 3 ... over all wires using it, page by page, left to right then top to bottom. No Mark wire is needed.
- Layers dialog: the Scheme box lists the built-in schemes (AC, DC, Global), your own, and "New...". New opens a builder: pick parts from the list (page, zone, col, incident, g_incident, phase and every Letter-rule pattern), add fixed text, reorder, name it. Saved with the project.

## 0.8.4: `<phase_incident>`
Scheme part for AC drawings: one number per *set* of parallel phase wires, so L1/L2/L3 of a run share it (`1L1 1L2 1L3`, then `2L1 2L2 2L3` after the next incrementing block). A set = nets on the same side of one block, nets drawn together as a multiline, and both sides of a non-incrementing block. Counting goes depth-first from the marked wire (or the top-left set): finish one branch before starting the next, top branch first. The counter is global across pages. Built-in scheme "AC sets" = `<phase_incident><L|T><phase>`.

## 0.8.5
- Layers auto-created for a multiline use the AC sets scheme (`<phase_incident><L|T><phase>`).
- Wire numbers can be clicked (select the wire), double-clicked (edit) or right-clicked. New number mode **Ignore**: never numbered automatically, type a number if you want one. Any wire-layer line (PE too) can be given a number by hand with right-click > Wire number...; update never changes it.
- Trim works on circles: the clicked part is cut out between the nearest crossings and the rest becomes an arc.
- Library right-click > Edit library...: opens the `blocks` folder; OK reloads, Cancel does not.
- The window opens maximized.

## 0.8.6
- **Arc tool (A):** click the two ends, then move the center; the radius follows and stops at a half circle. The arc bulges away from the center, so moving the center across the chord flips it to the other side.
- Trim also works on arcs (a trimmed circle becomes an arc, which can be trimmed again).
- Objects under the cursor turn magenta in Select, Trim, Fillet and Chamfer.
- Copy / Cut ask for a base point: it is set automatically (the first part's origin, otherwise the lower-left corner) and marked in magenta; click to choose another or press Enter to keep it. Paste holds the copy by that point.
- Placing a block on a wire that has a typed/locked/ignored number: the number stays with the longer piece, the new piece is automatic.
- Wire number dialog: "Clear (no number at all)".

## 0.8.7
- Dragging a block with slots: wires attached to its slots follow. Along the wire they lengthen / shorten; sideways a short square connector keeps the wire orthogonal. A wire that ends up running through the block's slots is trimmed to them. One undo step.
- Wire numbering: page and zone come from the marked wire the count started from, so a wire that continues through a contact keeps `0204` + incident even if it runs back into another zone (02040, 02041).

## 0.9.0: reports (File > Export)
- **Wire list (CSV):** one row per numbered wire: Wire, Layer, Page, Zone, From, To, Other connections (`TAG:terminal`, ordered left to right then top to bottom), length in inches, number mode. Uses the numbers on the wires, so press Update wire numbers first.
- **Wire labels (CSV):** one row per wire end for label printing: Label, This end, Other end, Layer, Page, Zone.
- **Bill of materials (CSV):** placed parts grouped by part number + manufacturer + description (each part's own overrides count): Item, Qty, Part number, Manufacturer, Description, Block, Tags, plus one column per extra block data field. Files open directly in Excel.

## 0.9.1: real block bounds
A placed block now counts with its real extent (graphics + slots, rotated / mirrored / moved) instead of just its origin: Align, Array (polar centre), Rotate / Mirror pivot, Copy and Zoom extents use it. Copy still defaults its base point to the first part's origin.

## 0.9.2
- **Wire labels CSV** matches the label printer example: one column `LabelText`, each wire number twice (one label per end).
- **F7 / F8 / F9 / F3 toggles** (Grid, Ortho, Snap, Object snap) moved from the toolbar to the status bar, next to the X Y readout.
- **Edit block (geometry):** right-click a block in the library (Edit block (geometry)...) or a placed part (Edit block geometry...). The block opens in its own tab "Block: NAME" with its drawing and a slot mark per slot; the magenta cross is the block origin. Edit with any tool (lines, circles, move, Slot tool for new terminals). Library > Apply block edit (Ctrl+Shift+B) saves it to the library and this project; every placed copy follows. Closing the tab asks to save. Existing slots keep their order so per-part terminal names stay attached; label text is rebuilt from the block's label lines. Wires already attached to a placed part do not move when its slots move (drag the part to pull them).

## 0.10.0: cross-references and off-page connectors
- **`{xref}` label line** (Block data: "Cross-reference", also hideable per part): a coil lists the page/zone of every contact linked to it (contacts take the coil's tag with Part properties > Pick...); a contact shows where its coil is; an off-page connector lists the other connectors with the same name. Updates as parts are placed or moved, on any sheet.
- **Off-page connectors:** Library > Add off-page connector block adds a ready-made `GOTO` block (a flag on one slot, label = name + `{xref}`). Any block can be one: tick "Off-page connector" in Block data. When placed it asks for a name; connectors with the same name on different sheets are one wire.
- **Numbering across sheets:** the count carries over a connector (a wire marked on sheet 1 keeps counting on sheet 2), both ends get the same number, and a typed number on either end wins. Phase-set and global counters still run per sheet, so a connector wire there takes the first end's number and the count skips one.

## 0.10.1
- **Blocks bring their layers:** making or applying a block records the definition (colour, linetype, weight) of every layer its graphics use, saved in the library file. Placing a block, or updating from the library, adds any layer the project lacks; a layer with no stored definition (older blocks) is added as a plain default layer. To give an older block its dashed look, open it (Edit block geometry) in a project that has the layer and Apply.
- **Closing a block tab:** the close button now shows on block-edit tabs (it was being removed); Library > Close block edit tab does the same. Unsaved changes ask Save / Discard / Cancel.

## 0.10.2: GOTO connectors
- Library > Add off-page connector block now adds **GOTO From** (wire at the flat back of the arrow, cross-reference inside the shape) and **GOTO To** (wire at the tip, no text, since the wire number says where it goes). Place one at each end, same name. Rotate / mirror (Ctrl+R / Ctrl+M) to suit the wire direction.
- New label position **Inside the part (small)**: small centred text inside the graphics.
- A label line with a blank value (hidden, or no tag yet) now draws nothing instead of showing `{tag}`.
- Each connector has one slot: it is the attachment point that trims the wire and joins the wire to its other end. Its terminal name is blank, so no number is drawn under it.
- Existing `GOTO` blocks are not changed; delete them and add the new pair, or set the label to Inside via Block data.

## 0.10.3
- A part with a single slot (the GOTO connectors) now trims the wire: the wire is cut at the slot and the piece under the symbol (the body side) is removed. Works when placing, and after moving the part. A wire that already ends on the slot, or runs square to the body, is left alone. Rotate / mirror the part to choose which side is removed.

## 0.10.4: GOTO follow-ups
- Library > Add off-page connector block adds **From** and **To** in a library folder **GOTO**. **To** is already turned 180 degrees (tip on the slot, body to the left).
- **Duplicate numbers:** Update wire numbers lists numbers used by more than one wire and asks whether to apply a goto. Wires are taken two at a time (sheet / position order): the first pair is a set, NUMBER-1 on both ends, the next pair NUMBER-2 ... A leftover wire gets its own number. Gotos are never reported as duplicates.
- **Wire number dialog:** `Ignore` is gone (Clear remains). New **Goto**: pick another numbered wire from a list; both wires become NUMBER-1 (the first set of that number); tying another pair to the same number makes NUMBER-2 on both ends. Picking a wire that is already in a set joins that set. Works on any sheet, as undoable edits.
- The border and title block ignore the mouse: no hover colour, nothing to select or delete.

## 0.11.0 - Rich multiline text
- The Text tool (and double-click on a text) opens an editor with **B / I / U**, **size** and **colour** per selection (Ctrl+B / I / U work).
- Size is relative to the text height (12 pt = normal). Colour "Default" follows the text's own colour.
- Field codes such as `{page}` and `{tag}` still work inside formatted text.
- Plain text stays plain; formatting is stored as light markup (`<b> <i> <u> <size=> <color=>`) with a `rich` flag.

## 0.11.1 - GOTO reworked
- A goto no longer renames wire numbers. Applying one (Update numbers > duplicates > Yes, or Wire number > Goto) places a **From** connector on one wire and a **To** connector on the other, both named `NUMBER-1` (the next set `NUMBER-2` ...).
- Blocks go on a free end of each wire (From where the wire leaves to the right, To where it arrives from the left), turned to suit. A wire with no free end is reported; place those by hand.
- Wire menu > Goto: this wire gets the From, the picked wire the To, and this wire takes the picked wire's number.
- Sets tied by a connector named `NUMBER-k` are not reported as duplicates.

## 0.11.2 - Goto direction
- Wire number > Goto: the selected wire is the **To** end, the picked wire the **From** end (the selected wire takes the From wire's number).
- If the picked From wire already has a From connector, its name is reused and only a To is added, so one From can feed several Tos (all named `NUMBER-k`).

## 0.12.0 - DXF export
- Export > DXF - this sheet / all sheets (one file per sheet, `name_NN.dxf`). Needs `pip install ezdxf`.
- Parts are real DXF **blocks** (BLOCK + INSERT, rotation and mirror kept). Each INSERT carries attributes: TAG, DESCRIPTION, PART_NUMBER, MANUFACTURER, XREF, TERM1..n (terminal names) and the block's own data fields. The stacked label (tag / description / part label / xref) is visible; the rest are invisible attributes.
- Layers keep colour, linetype and lineweight. Plain text becomes TEXT; multi-line and rich text become MTEXT with bold / italic / underline / size / colour. Filled dots become hatches. Wire numbers are text on the layer WIRE_NUMBERS. The sheet frame and title block are included.
- Not exported: logo image, bundles, slot marks, field codes inside a block's own static text.
- The off-page **From** block now shows its cross-reference to the right of the arrow (new From blocks; delete the old one from the library folder GOTO to get the new one).

## 0.12.1
- Library > Add off-page connector block now offers to **replace** an existing From / To with the current default (this is how the From label moves to the right; placed ones update).
- A failed DXF export shows the error type and a Details box with the full trace.

## 0.12.2
- Fixed Export > DXF doing nothing (it called the current sheet wrongly).
- Fixed a hover-highlight error after deleting an item.

## 0.13.0 - PDF export, export folders and names
- Export > **PDF - all sheets**: writes `pdf/<tab name>.pdf` for every sheet (e.g. `pdf/01 Power Main.pdf`) plus one merged file `pdf/<Job>.pdf` (Job from Sheet > Title / project info; the project file name if blank). **PDF - this sheet** writes just that sheet's file.
- Export > **DXF** now follows the same scheme: `dxf/<tab name>.dxf`, no file dialog. Both folders are created next to the project file; the project must be saved first (you are asked).
- PDFs are vector, black on white, without grid or editing marks; hops, junction dots, wire numbers, rich text and the title block are included. Sheets of different sizes keep their own page size in the merged file.

## 0.13.1
- DXF export: layer names that differ only in upper / lower case (e.g. Dashed and DASHED) no longer stop the export; they are one DXF layer.

## 0.13.2
- The title block (the right-hand column) is drawn at double line weight on screen, in PDF and in DXF. Works on existing projects too (nothing stored changes); border and zone markers are unchanged.

## 0.14.0 - Rule check, heavier border
- The border now has the same (double) line weight as the title block; the zone markers stay light.
- **Sheet > Rule check...** lists probable mistakes and changes nothing: duplicate tags (a coil and its linked contacts are fine), parts that should have a tag but have none, slots with no wire, wires no marked wire reaches, duplicate wire numbers (goto sets are fine), broken tag links, and off-page connectors that appear only once.
- The list stays open while you fix things: double-click a line to jump to the sheet and spot, "Check again" refreshes, a filter picks one category, Export CSV saves the list.

## 0.15.0
- Layers added automatically for a block that brought no layer definition are now named-aware: a layer called "Dashed" is dashed, one with "Gray"/"Grey" in its name is gray (color 8).
- **Q** marks the selected wire (or the wire under the cursor) in the Select tool; same as right-click > Mark wire.
- Every export ends with a verification window listing the files written (size, folder, Open folder button): PDF, DXF, wire list, wire labels (how many labels, two per wire) and BOM.
- BOM: off-page connectors are no longer listed; the window warns when Part Number is blank, naming the parts.

## 0.15.1
- The text editor has **Justify L / C / R** buttons. The choice applies to the whole text (its point is the left edge, middle or right edge) and is kept when you edit a text later; new texts start with the text style's justification.

## 0.16.0 - Cover sheet
- **Sheet > Add cover sheet**: the 11x17 sheet with the title block and zone markers taken away and the border stretched over their place. It is page 00, always the first tab, not counted in "01 OF nn", and exports as `Cover Sheet.pdf` / `.dxf` (first page of the merged job PDF).
- It carries **COVER SHEET** centred on the sheet in 48 pt text, justified center. It is an ordinary text object: double-click to change the words, size, color or justification.
- **Sheet > Cover sheet image...** places a picture above the text (fitted, aspect kept); **Remove cover sheet image** takes it away. One cover per project.

## 0.16.1
- The cover sheet image can be moved and resized (Select tool): click the picture to select it (dashed outline and four corner handles), drag it to move, drag a corner to resize (proportions kept, the opposite corner stays put). Undo/redo work; Esc deselects or cancels a drag. The position and size are saved with the sheet.

## 0.17.0 - Sheet type and renumbering
- **Sheet > Sheet type (1 / 2 columns)...** switches the current 11x17 sheet between 1 column (zones 00-24) and 2 columns (00-49) in either direction. The zone markers change; everything drawn stays. Press Update wire numbers afterwards, since zones feed the wire numbers.
- **Deleting a sheet renumbers the rest automatically** (delete 02 and 03 becomes 02, 04 becomes 03 ...). **Sheet > Renumber sheets** does the same on demand for any gaps. The cover stays 00, tabs and "01 OF nn" follow, goto targets follow. Wire numbers are not recalculated until you press Update wire numbers; numbers you typed by hand are left as typed.

## 0.18.0 - Open a DXF for geometry and blocks
- **File > Open DXF (scratch tab)...** reads an ASCII DXF into its own tab (named "DXF: file.dxf"). The tab is not part of the project and not saved: use it as a work bench with the normal tools - select, **copy with a base point into any sheet**, or **Make block** from a selection (add Slot marks with the Slot tool first for wire numbers, then Library saves it like any block).
- Units are asked each time, pre-selected from the file's own unit setting when it has one (inches, feet, millimeters, centimeters, meters). Everything is converted to inches, and the drawing is moved so its lower left corner sits near (1, 1).
- Comes across: lines, arcs, circles, polylines (old and LWPOLYLINE, with curved segments as arcs), ellipses (as short lines), text and multi-line text (MTEXT formatting becomes plain text, alignment is kept), layers (color, dashed / dotted linetype) and per-object colors. Mirrored arcs are handled.
- **The drawing's own blocks** (symbols placed with INSERT) come across as project blocks (Library > "This project only"; right-click > Save to shared library...), with rotation and mirror kept. A text/attribute "WIRE#" inside a block becomes a wire slot (T1, T2 ...). A block whose name is already in use is renamed "name_dxf". Inserts drawn with a scale other than 1 are placed as plain geometry.
- Not brought across, and listed in a message after opening: splines, hatches, solids, dimensions, leaders, images and 3D objects. Binary DXF files are refused (save as ASCII DXF).
- Closing the tab asks first if you changed it.

## 0.18.1
- Goto connectors: when a wire has two free ends, the **From** now goes on the **left** end and the **To** on the **right** end (it was the other way round). A wire with only one free end (the other end on a part's slot) still uses that end whichever side it is on, so no slot is needed to steer it.

## 0.19.0 - Big blocks, label placement, Move sheet
- **Selecting big blocks:** a placed block larger than 1.5 in (either way) is picked by clicking its lines, slots or text, not its empty inside, so a PLC across both columns no longer hides what is under it (a box dragged over the whole block still selects it). Smaller parts stay clickable anywhere on the body.
- **Block label corners:** Make block / block properties > Stacked label > Position has new choices **Inside, top left / top right / bottom left / bottom right** (the text stack sits in that corner of the block instead of the middle of its box).
- **Drag the label of one placed part:** select a part and a purple grip sits on its label; drag it anywhere (undoable). Right-click > **Reset label position** puts it back. The DXF export follows the dragged position.
- **Sheet > Move sheet...:** give the current sheet another position (2 -> 3: the old 3 becomes 2). Tabs, "PAGE n OF m" and goto targets follow. Then press **Update wire numbers**: wire numbers are recalculated for the new pages, and **goto connectors are renamed to the new numbers** (07-1 becomes 09-1 when their wires became 09; the -k suffix is kept, bumped if the name is taken).

## 0.19.1 - Goto ends, typed numbers
- Goto connectors: From defaults to the RIGHT end of a wire, To to the LEFT end. If a part (slot) sits on the default end, the other end is used.
- Update wire numbers now says when wires have typed (override) numbers - they do not follow a moved sheet - and offers to switch them back to automatic and update again.

## 0.19.2 - From is the number source
- Wires tied by a goto now take the number of the wire that carries the **From** (source); the To wires (destination) follow it, wherever they are. Before, the lowest sheet won, so a From on sheet 3 showed sheet 1's number. Typed/locked numbers still win. Connector names (NUMBER-k) follow after Update wire numbers.

## 0.19.3 - One pass, no gaps
- A To wire takes its From's number inside the same Update; it no longer uses up a count in global-counter schemes, so no gap is left on page 1.

## 0.19.4 - Exclude from BOM, rotated labels
- Block properties: **Exclude from BOM** checkbox (the part is left out of the bill of materials; saved with the block).
- A block's label text (From cross-reference, etc.) flips to the outside when the block is turned round (180 degrees), instead of running back over the block.

## 0.19.5 - Goto never doubles a connector
- Applying a goto no longer adds a From (or To) to a wire that already carries one. The existing connector is kept and the new end joins its name, e.g. a wire with From GND gets no GND-2; the other wire gets a To called GND. If the two wires already carry different names nothing is added and you are told.

## 0.19.6 - Number from the To
- A wire no marked wire reaches, but that carries a goto connector named NUMBER-k, now takes NUMBER from the connector's name when wire numbers are updated (no "not reached" warning).

## 0.19.7 - Part properties, grid origin, ortho, PDF centring, speed
- **Exclude from BOM** is now a checkbox in Part properties (per placed part); it is no longer in the block dialog.
- Editing a block: the block origin now sits on a major grid crossing (5.95, 5.95; the grid passes through it), so pasted geometry lands on the grid.
- Ortho (F8) holds a drag (moving selected objects) to one axis, with Snap grid (F9) on or off.
- PDF export: the frame (border + title block) is centred on the page, 0.25" all round.
- Selecting many lines is lighter: line hit shapes are cached, grips are calculated once per selection (not on every mouse move / repaint) and the Properties panel refreshes once after the selection settles.

## 0.20.0 - Panel layout (2D, to scale)
- **Panel > New panel layout...** makes a panel sheet: type the back plate size (inches or mm) or take it from a block that has a footprint.
- **Panel > Insert DIN rail / wire duct...**: pick a size, then click to drop a 1 in long piece. **Space** turns it (90 degrees). Select it and drag the yellow end handles to the length you want (the length shows while you drag). **L** (or Panel > Lock / unlock) locks a rail / duct so its ends cannot be dragged by accident. Panel > Size of selected... types exact length / width / depth.
- Snapping while placing or dragging an end: edges and centres of the other objects (a guide line shows), plus an optional gap (Panel > Spacing between objects...). Parts that mount on a DIN rail snap their rail centre line onto the rail and turn to follow it (Space then flips them 180 degrees).
- **Library > Edit data** has a panel footprint: width, height, depth, mounting (DIN rail / back plate) and where the DIN rail centre line crosses the part.
- **Panel parts** list (View menu): the schematic's parts (non-connector, not excluded from the BOM) not yet on a panel; double-click one to place it. Parts without a footprint are greyed.
- Panel > Check layout: overlaps, parts off the plate, rail parts not on a rail. Panel sheets print to PDF and export to DXF at 1:1 (inches). Objects keep a profile + length + depth, ready to extrude to 3D later.

## 0.20.1 - Panel toolbar, terminal blocks, dimensions
- README versions are now in order (oldest first).
- Lock / unlock a DIN rail or duct is on the right-click menu (and the L key), no longer in the Panel menu.
- A **Panel toolbar** appears to the right of the tools whenever a panel layout sheet is open: new layout, rail, duct, part, terminal blocks, ungroup, dimension, size, spacing, dimension units, check.
- Block data: **Mounted to backplate** checkbox; the footprint, units, mounting and rail centre line only show when it is ticked. Mounting is DIN rail (default) or back plate; there is no "none".
- **Terminal blocks** exist only on the layout: define the block like any other (Mounted to backplate, size), then Panel > Add terminal blocks... picks the block and a quantity; the stack goes down as one group, Space turns the whole group, and right-click > Ungroup terminal blocks splits it into separate blocks. They are added to the BOM (grouped by part number; blocks you excluded are left out); right-click > Exclude from BOM leaves a stack out. Panel > Size of selected changes the quantity.
- **Dimensions** (Panel > Dimension): pick two points, then click where the line goes. Horizontal or vertical only; the direction follows the two points and Space switches it. Drag the yellow / blue handles to move the line or a point. Shown in inches or mm (Panel > Dimension units); they print to PDF and export to DXF.

## 0.20.2 - Lock, dimension text, footprint profiles, terminal labels
- **Lock** now also stops a DIN rail / duct from being moved (dragging, align, rotate), not only resized. Unlock it to move it.
- **Dimension text height**: double-click a dimension, or right-click > Dimension text height..., to set it for the selected dimensions (arrows scale with it). With nothing selected, Panel > Dimension text height... sets every dimension on the sheet. Shown in the sheet's dimension units; exported to DXF at that height.
- **Footprint profiles**: the schematic keeps one generic block (breaker, contactor, fuse holder...) while the layout differs per part. Part properties (double-click a part) now has Hyperlink and **Panel footprint (to scale)**: width, height, depth, mounting, rail centre line. Paste the manufacturer, part number and/or hyperlink and the footprint fills in from the profile; change a value to overwrite it. On OK the profile is saved to a hidden, readable file, `.electro_profiles.ini`, in the project's folder (the current folder if the project is unsaved):
  ```
  [Siemens 3RT2015-1BB41]
  manufacturer = Siemens
  part_number = 3RT2015-1BB41
  hyperlink = https://...
  width = 0.9
  height = 3.1
  depth = 3.5
  mounting = rail
  rail_cl = 0.0
  units = in
  ```
  Parts are matched by manufacturer + part number (or by hyperlink). You can edit the file by hand; `units = mm` is understood. The Panel parts list and placing a part use the profile first, then a footprint saved on the part (no manufacturer/part number), then the block's own footprint.
- Library folders now start **closed**.
- **Terminal labels**: terminal blocks carry an identifier (default TB1, TB2...) and each terminal is labelled TB1.1, TB1.2... (editable first number). Panel > Add terminal blocks asks for the identifier; double-click a stack (or right-click > Terminal labels...) to change the identifier, renumber, or type any label. Ungrouped blocks keep their labels. Labels show in each cell and in the DXF.

## 0.20.3 - One Part properties dialog, profile per part
- **Part properties** replaces both Block data and the old part dialog. It opens from Make block, the library (double-click / Edit) and a placed part (double-click). The **Type** decides which fields show; the type belongs to the block (all copies):
  - *On back plate*: everything, including Profile and the to-scale footprint.
  - *Not on back plate*: everything except Profile / footprint (still in the BOM; not on the layout, not in the Panel parts list).
  - *Off-page connector*: name, folder, tag prefix, tag, cross-reference.
  - *Exclude from BOM*: name, folder, wire numbering, description, tag. Left out of the BOM and the layout.
- The "show" checkboxes sit next to Description, Part number, Tag and Cross-reference. Fields marked "(all copies)" change the block; the rest belong to that placed part. **Edit geometry** (bottom) saves and opens the block's drawing.
- **Profile per placed part**: pick a saved profile from the drop-down, or paste a manufacturer / part number / hyperlink; a match selects the profile and fills the footprint. A part number that is not in the list is a new profile, saved automatically on OK. Changing a value on an existing profile updates that profile (every part using it follows). Four contactors of one block can each have their own profile. Select several parts, right-click > Apply footprint profile... to give them all the same one.
- The footprint list (Panel parts, placing) uses the part's profile, then a footprint saved on the part, then the block's own.
- **Add terminal blocks** lists the blocks in the library folder **Terminals**; the identifier starts from the block's Tag prefix and counts up (TB1, TB2...).
- The Panel parts list refreshes when Part properties closes (the "no footprint" mark clears).
- "Exclude from BOM" per part (0.19.7) is now the block's Type; files that already have it on a part still honour it.

## 0.20.4
- Part properties: typing a different manufacturer / part number on a part that has a profile selected now creates a new profile instead of renaming the selected one.

## 0.20.5 - Profiles per block, edge snapping
- **Profiles belong to a block.** Each profile in `.electro_profiles.ini` has a `block = Fuse` line; Part properties (and Apply footprint profile...) list only the profiles of the block being edited, e.g. Fuse: FU-DN, 1234; 2p Breaker: GMCBU-2B. A new profile is named after its part number (a duplicate gets "(2)"); edit the ini to rename. Profiles saved by 0.20.2-0.20.4 are given to the block of the parts that use them the first time Part properties opens.
- Pasting a part number only matches that block's profiles; a hyperlink alone matches only when no part number is given.
- **Snapping on the panel layout**: dragging parts / rails / ducts snaps the selection's edges and centres to the other objects, or the panel gap away from their sides (as when placing). Ortho keeps the drag on its axis.
- Add terminal blocks: quantity defaults to 1.

## 0.20.6
- Part properties: choosing a profile (mouse, keyboard or wheel) always fills manufacturer, part number, hyperlink and footprint; moving focus out of a field no longer resets the selected profile unless the text was changed.

## 0.20.7
- The footprint profiles file `.electro_profiles.ini` now lives in the **block library folder** (with the blocks), not next to the project, so every project shares it. A file left next to a project by 0.20.2-0.20.6 is copied into the library the first time that project is opened, if the library has none yet; after that the library's file is the one used (merge old entries into it by hand if you had profiles in several project folders).

## 0.20.8 - Load fix, marked-wire zones, panel layouts last, 11x17 panel PDF
- **Fix:** projects and library blocks saved by 0.20.3-0.20.7 after Part properties stored `exclude_bom="False"` and could not be loaded. They load again (old `False`/`True` are understood) and new files store 0/1.
- **Wire numbers:** a net's zone now comes from the end of the wire you **marked**, not from the net's left-most point. A marked wire in zone 13 on a net that also reaches zone 16 is numbered from zone 13 (mark 1 + zone 13 = 01131). Nets whose marked wire was already at the left-most point are unchanged.
- **Panel layouts are always the last sheets.** Sheet > Add sheet inserts before them (the layout moves up one page, its tab stays last); moving or renumbering sheets keeps them last; New panel layout goes after the last layout.
- **Panel layout PDF**: printed on an 11x17 landscape page with the border and title block (no zone numbers). The whole drawing (plate, rails, ducts, parts, dimensions) is scaled uniformly to fit the drawing area and centred, so nothing is clipped. The layout on screen and the DXF stay 1:1 and are not changed.

## 0.20.9
- Panel layout PDF: the title block now fills in (job, drawn, date, page, title lines; the layout's name if the title lines are empty).
- Dimensions on layouts show one decimal in inches (12.5") and whole millimetres (318), on screen, in the PDF and in the DXF.

## 0.21.0 - Reference PDFs, terminal labels from wire numbers
- **Reference PDFs**: File > Open reference PDF... shows a PDF in a tab (several can be open). The PDF is **embedded in the project file**, so it travels with it and reopens in its tab. Closing the tab asks, then removes it from the project completely. PDF export > all sheets appends the reference PDFs after the drawings in the merged job file (not in the per-sheet files). DXF export ignores them. Needs `pip install pypdf` for the merge (without it the export says they were left out) and the PDF viewer from PySide6 (`PySide6-Addons`, normally installed with PySide6).
- **Terminal labels from wire numbers**: in the terminal labels dialog (double-click a terminal block), select a terminal and press *Label from wire numbers...*. The list shows every wire number that ends at a dot with the number of dots it reaches, e.g. `01131 (8)`. Double-click / Apply labels the selected terminal; right-click > *Apply to multiple...* asks how many terminals (default: the count, 8 here) and labels that many in a row from the selected terminal, overwriting what is there. If the stack has too few terminals left, it asks whether to add the rest to the stack. The dialog now also has a **Quantity** for a stack (the stack grows or shrinks by whole blocks). Run Update wire numbers first so the list is current.

## 0.21.1
- Label from wire numbers: the dots are now the automatic junction dots (where wires tee together) as well as dots placed with the Dot tool; 0.21.0 only looked at placed dots.

## 0.21.2
- Label from wire numbers: the list shows how many dots of each number are still unlabelled ("01131 x 2" after 6 of 8 are applied), counting every terminal on every layout; fully used numbers are greyed and can still be applied (overwrite). Apply to multiple defaults to the remaining count. Every terminal, labelled or not, stays in the BOM.

## 0.21.3
- Part properties: a blank tag, or just the block's prefix (e.g. "PS"), now counts as automatic, so Update tags numbers it (PS0111). Any other typed tag stays manual and is skipped by Update tags.

## 0.21.4
- Panel layout parts follow their schematic part's tag: Update tags and editing the tag in Part properties now rename the matching parts on the panel layout (PS -> PS0111). Parts already stale in a file are fixed by pressing Update tags once.

## 0.22.0 - parametric layout dimensions
- A dimension's ends attach to the object edge / centre they sit on when you draw it (the smallest object wins, so a part beats the back plate). Dimensions already in a file attach the same way when the layout opens. Ends on no edge stay free; dragging a dimension point free of its object detaches it. Pasted dimensions are not attached.
- Moving, resizing, rotating or undoing an object updates the dimensions attached to it.
- Change a dimension: double-click it (or right-click > Dimension value...) and type the value. Both objects unlocked: both move, half each. One locked: the other moves the whole way. Both locked: refused with a message.
- Move an object: an unlocked object dimensioned to it follows along the dimension's direction, so the dimension keeps its value; the chain continues through further dimensions and stops at locked objects (that dimension then changes). A dragged object moves only along the dimension's axis for its neighbour.
- Lock (L / right-click) now works on every layout object (back plate, parts, terminal stacks as well as rails and ducts), shown by a small ring. Lock the back plate to keep it fixed.
- Dimension text height moved to the right-click menu only (double-click now edits the value).

## 0.23.0 - header styles
- **Header styles** (toolbar: Header styles...): a named style saved with the project that says how a part's label looks. It is a multi-line rich-text template with the variables `{DESC}` description, `{PART}` part number, `{LOC}` tag and `{XREF}` cross-reference (`{TAG}` = `{LOC}`, `{PART#}` = `{PART}`). Select a variable in the editor and give it its own size, colour and font (new Font box in the rich-text editor; stored as `<font=...>`). Per style: text height, font, justify (automatic = what the label position needs), line spacing.
- A block picks a style in Part properties (**Header style**, next to Label position; "None" keeps the old separate lines, so existing files look the same). The label position still decides where it sits. Sizes are fixed - nothing shrinks to fit.
- A line whose variables are all empty (or switched off in Part properties) drops out and the header closes up. Labels that grow upward (above, bottom corners) stay put at the bottom line.
- Header styles live in the project; a library block that names a style the project lacks uses the project's first style. Renaming a style updates the blocks that use it.
- DXF: a block with a header exports a HEADER attribute holding the plain text.
- Text styles (toolbar box, dialog, Properties "Text style") are removed; a hidden Default remains so old files open.

## 0.23.1
- Header styles: new **Distance from part** (default 0.1 in) sets how far the text sits from the part (above: from the top; right: from the side; inside: from the corner). Set a smaller value for styles used on small parts.
- The Header styles dialog no longer has Text height or Font; set sizes and fonts per variable in the text editor (12 pt = the normal 0.1 in height).

## 0.23.2
- Header styles: Distance from part accepts negative values (down to -2 in), which pull the text down onto the part.

## 0.24.0 - manual and packaging
- **User manual:** `docs/Electro_qt_Manual.pdf` (rebuild with `python docs/build_manual.py`, needs reportlab). Help > User manual (F1) opens it.
- **Packaging** (`packaging/`): `build_windows.bat` (PyInstaller one-folder + Inno Setup installer `dist\Electro_qt_Setup.exe`), `build_linux.sh` (PyInstaller one-folder + `dist/Electro_qt-<version>-linux.tar.gz`), `electro_qt.spec`, `electro_qt.iss`, `electro_qt.desktop`. Also `pyproject.toml` / `requirements.txt` (`pip install .`).
- A packaged build keeps the default block library in the user's data folder (`%APPDATA%\Electro_qt\blocks`, `~/.local/share/Electro_qt/blocks`), filled once from the shipped `blocks`, because the install folder may be read-only (`electro/paths.py`). Preferences stay in QSettings (registry / ~/.config).
- Build on each target system (a Windows build must be made on Windows, a Linux build on Linux). The installer and packaged builds have not been built or run here.

## 0.25.0 - Wires
- **Multiline is now Wires (W)**; **Standards is now Wires...** A *wire set* has a name, numbering scheme and 1-4 wires (AC schemes have a quantity, DC draws one). Each wire: label, layer, colour, line type, line weight, numbered or not. All wire layers are created and kept in step from this dialog (`electro/wires.py`); renaming a layer there renames it everywhere.
- **Layers dialog** shows drawing layers only (no Wire layer tick, no numbering box). Existing wire layers not in a set become one-wire sets. Deleting a wire that has drawing on its layer keeps the layer as a one-wire set.
- A one-wire set draws plain lines (no bundle).
- **Header styles** moved: Library > Header styles..., and a Styles... button beside the Header style box in Part properties. Removed from the toolbar.
- **PDF export** shows a progress window listing each file as it is made, then the result window.
- Manual updated.

## 0.25.1
- Fixed: the PDF progress window would not close (a method name clashed with Qt's own `done`).
- Fixed: Wires dialog refused every click with "layer name already used". The default sets (e.g. 480 VAC 3ph+PE and 3ph) share layers on purpose; sharing is allowed again, and editing a shared layer's colour / line type / weight / number tick updates every set that uses it.

## 0.26.0 - packaging, icon, revision cloud
- **Smaller package:** `packaging/electro_qt.spec` excludes the PySide6 modules the program never imports (web engine, 3D, QML/Quick, multimedia, charts, ...). Only QtCore / QtGui / QtWidgets / QtPdf / QtPdfWidgets remain. Rebuild to see the new size.
- **Icon is part of the install:** Windows - the exe, installer, uninstaller, Start-menu and desktop shortcuts carry `icon.ico` (installed as `Electro_qt.ico`). Linux - the tarball holds `install_linux.sh` (per-user in `~/.local`, or `--system`, `--uninstall`) that installs the program, a menu entry and the icon; the window is tied to that launcher (`setDesktopFileName`).
- **Revision cloud (K):** click two opposite corners; the rectangle is outlined with scallops (`Cloud`, a `Rect` that draws arcs, saved in the job, exported to DXF as arcs). Select it for corner grips to stretch; right-click > Cloud scallop size... (default 0.3 in; also used for new clouds). Moves, copies, rotates in 90 degree steps and mirrors like a rectangle.

## 0.26.1
- Fixed: after a tool finished (or right-click repeated it) the old tool and Select (V) were both highlighted on the toolbar. The toolbar follow code blocked the action signals the exclusive group needs to un-tick the previous tool. Now exactly one tool is highlighted: Select after a tool finishes, the repeated tool after right-click.

## 0.26.2 - faster part-property updates
- Profiled on Router.eqt: the model side (load, field refresh, wire numbering, label resolve) takes well under 0.3 s for the whole job; the time was in redrawing. Five sheets each hold a 2,700-line block (A6_RS), and every Part properties change rebuilt all nine sheets, creating (and hit-test stroking) a graphics item per line - roughly 20,000 items per edit.
- A placed block now draws its lines / arcs / open circles as one path per style (`BatchItem`) instead of one item each; text and filled dots are unchanged.
- A part-property change redraws only the sheets that place that block (plus panel sheets), with a wait cursor. Other full rebuilds (layers, sheet add ...) are unchanged but are faster through the batching.
- Not measured in the sandbox (no Qt there): please time it on Router.eqt and report.

## 0.27.0
- **Opening a project** shows an "Opening project" window with a bar and what it is doing (reading the file, library, drawing sheet n of m).
- **Title block changes** redraw the visible sheet at once and the other sheets one by one in the background (status bar: "Updating sheets... n left"), so the window no longer freezes while every sheet of a big job is rebuilt.
- **Adding wires / any edit:** the cross-reference refresh (every sheet) and the Panel parts list now run 250 ms after the edit instead of inside the click, so drawing a chain of wires is not held up and repeated edits share one refresh.
- **Timing switch:** start with `ELECTRO_PROFILE=1` (Linux: `ELECTRO_PROFILE=1 python run_electro.py`; Windows: `set ELECTRO_PROFILE=1` first) and any step over 20 ms prints its time to the terminal (`scene.add_entities`, `scene.rebuild`, `scene.refresh_wire_labels`, `main.refresh_after_edit` ...). If something is still slow, send me those lines.
- Not measured in the sandbox (no Qt there). On Router.eqt the model-side work behind every one of these steps (numbering, labels, xrefs, parts list) measured under 0.02 s in total, so the time is in drawing items.

## 0.27.1
- From the profile on Router.eqt: placing the 2,700-object A6_RS block took ~0.8 s per copy to build, every time any sheet was redrawn, while small parts took 40-130 ms. The model side was already fast, so the cost was in drawing; the text (outlining each string with the font) is the prime suspect. Text outlines are now cached per (font, string, alignment), so a string is shaped once and every later redraw reuses it.
- With `ELECTRO_PROFILE=1` a slow placed part now prints a split: `BlockRefItem <block>: resolve ... ms, others+text (n items) ... ms, batches (n) ... ms`.

## 0.27.2
- Profiling detail: with `ELECTRO_PROFILE=1` the program prints its version at start, and a slow `_add_item` is split into building the item and `scene.addItem`; a slow outline (`shape`) of a placed block prints who asked for it. (The 0.27.1 profile showed building the block takes under 50 ms but adding it to the scene ~0.8 s.)

## 0.27.3
- **Fix:** the line batching announced in 0.26.2 had been applied to the wrong class (`SlotItem`, the slot marks shown while making a block) instead of `BlockRefItem`, so placed blocks were still built one graphics item per line (~0.8 s for each 2,700-line A6_RS). Batching is now in `BlockRefItem`; `SlotItem` is back to its original code. The 0.27.2 profile showed the cost was in building the item (780 ms) and not in adding it to the scene (56 ms).

## 0.27.4
- Your 0.27.3 profile: placing A6_RS fell from ~850 ms to ~170 ms, of which ~150 ms was copying the block's 2,700 objects (deep copy). Lines, arcs and circles now take a plain copy (`geometry.clone_entity`); on Router.eqt the copy step measured ~12x faster (246 ms -> 20 ms here). Copy / paste uses the same function, so it is faster too.

## 0.27.5
- **Fixed numbering of 3/07 and 4/07** (Router.eqt): on sheet 2 one wire (the 0 V rail, locked 02022) carries two From connectors, `0V-Input` and `0V_Output`. The numbering kept that wire in only one of the two connector groups, so the To wires of the other name (sheets 3, 4 and 8) were left with the placeholder "~" and never received the number, while `0V_Output` on sheets 5-7 and 9 did. A wire holding the From of two names now gives its number to both. Test added.
- Tip: those two names are one wire, so you may want to use one name for both.

## 0.28.0 - BOM items and addendum
- **BOM item tool (B):** a boxed marker `#Q7555-1  10 ft` placed on a sheet (`m.BomItem`, a Text with part number, manufacturer, description, hyperlink, quantity, unit and *Combine*). Its dialog has a part-number pick list (type to filter) filled from the BOM items and addendum already in the job; picking one fills the other fields. Double-click edits. Saved in the sheet, so it survives every BOM export.
- **Combine** (off by default): off = each marker is its own BOM line; on = markers with the same part number + manufacturer + unit are added into one line (their sheet/zones are listed in Tags).
- **File > BOM addendum...:** a table in the project (`Project.addendum`) of always-included lines (part number, manufacturer, description, hyperlink, qty, unit, note). A line matching combining BOM items is added into theirs.
- BOM CSV: new **Hyperlink** column (also filled from placed parts' library hyperlink); BOM items / addendum come after the placed parts, with a unit in the Qty cell ("15 ft"). DXF export draws the marker's box. Logic is Qt-free in `electro/bomextra.py` (tested); the dialogs and marker drawing are untested in the sandbox.

## 0.29.0 - Profile families
- `part_number` in a profile may be a list `{A, B, C}`; each placed part keeps its own part number, the profile supplies the footprint and the drop-down. Single values still work.
- Part number in Part properties is an editable drop-down (the selected profile's list; with no profile, every part number of the block's profiles). Typing a new number with a family selected adds it to the list on OK (the note under the footprint says so); a different manufacturer makes a new profile. One hyperlink per family.
- Parts that are *Not on back plate* now show the Profile row: the profile keeps only part numbers + link (size 0).
- Library > Profiles...: edit/rename/delete profiles, their part-number lists, link and size. (Renaming does not touch parts that name the old profile; they still match by part number.)
- Apply profile to a selection no longer overwrites each part's own part number for a family.
- Qt-free logic tested (`test_profile_family_part_number_list`); the dialogs are untested in the sandbox.

## 0.29.1 - Explicit new profile
- Part properties: **New...** beside the Profile box makes a profile by the name you give (it takes the manufacturer / link shown; written on OK). Profile "(none)" keeps the footprint on the part only.
- Pressing OK no longer creates a profile named after the part number (the cause of the stray profiles / part numbers). A typed part number joins the *selected* profile's list; nothing is created unless you chose New....
- `profiles.save(section=name)` creates the section by that name when it does not exist yet.

## 0.29.2 - BOM hyperlink
- The BOM Hyperlink column used the block's default link only, so a link set on the placed part (Part properties) never appeared. It now uses the part's own link, falling back to the block's. Long links are written in full.

## 0.29.3 - Profile (none) sticks
- Choosing **(none)** as a part's profile is remembered (`profile = (none)` on the part). Before, the part's manufacturer / part number matched a profile again the next time the dialog or the layout looked, so (none) could not be kept.

## 0.30.0 - Wire size and type
- Each wire in a wire set has **Size** (free text) + **Unit** (blank | AWG | MCM | IEC | mm²) and **Type** (editable drop-down; MTW, THHN, UL1007, UL1015, UL3173 plus any you type), with independent **Show size** / **Show type** ticks. They are stored on the wire's layer (`Layer.wire_size/size_unit/wire_type/show_size/show_type`) and in the set (`MultilinePreset.sizes/size_units/types/show_sizes/show_types`), saved in the project; layers shared by two sets are kept in step.
- Displayed on one line (`18 AWG  THHN`), 70% of the number height, opposite the number (below a horizontal wire, right of a vertical one), also for un-numbered wires (`numbering.net_notes`). DXF export includes it (layer WIRE_NUMBERS).
- The type list is global (`.electro_wire_types.txt` next to the profiles file; `wiretypes.py`); typing a new type in the Wires dialog adds it on OK; "Remove a wire type from the list..." deletes one.
- Wire list export: new **Size** and **Type** columns.
- Qt-free logic and file round trip tested; the dialog columns and the on-sheet text are untested in the sandbox.

## 0.31.0 - Scripts on events, Export All
- **File > Scripts...** (`electro/hooks.py`, `ui/hooksui.py`, `ui/scriptsdlg.py`): a Python script to run pre and/or post Startup, Shutdown, Number wires, Library save (block library folder), Profiles save. Run as `python script.py EVENT PHASE PROJECT`, environment ELECTRO_EVENT / PHASE / PROJECT / LIBRARY / PROFILES / VERSION, working folder = the script's, output captured to a session log. Settings in QSettings (machine), JSON; interpreter and time limit configurable (packaged app has no usable Python of its own).
- Startup pre runs before the window and the library are created; Startup post after the window shows. Number wires saves the project before its pre and post script; failing pre cancels the numbering. Shutdown pre failure asks "Close anyway?". Library / profiles saves: `LibraryStore.before_write/after_write` and `profiles.before_write/after_write` hooks, one pre before the first write of a burst and one post 1 s after the last (flushed at shutdown); failing pre only warns there.
- **File > Export > All**: wire list, wire labels, BOM, PDF (all), DXF (all), in menu order, each as chosen by hand.
- Tested: the script runner (args, environment, failing / timing-out / missing scripts, config). The dialog, event wiring and Export All are untested in the sandbox.

## 0.31.1 - Startup script result shown
- The Startup pre script runs before the window exists, so its result was not shown anywhere. It is now in the Scripts log and the last line of its output is shown in the status bar for 15 s.

## 0.32.0 - Size / type per wire
- `Line.wsize/wunit/wtype`: a wire's own size, unit and type (blank = the wire layer's default, which the Wires dialog columns now call "Default size / type"). Right-click a wire > **Wire size / type...**, or the same fields in the **Wire number...** dialog; applies to the whole net (all selected wires' nets) and is kept by Trim.
- `numbering._resolve / wire_overrides / net_override`: a wire is a net, or the nets a connector group joins across sheets; any piece with an override sets it for the whole wire; clashing pieces give an Update-wire-numbers warning. The on-sheet text and wire list use the effective values; other sheets' labels are redrawn after an edit (not after undo / redo of it on another sheet).
- Wire list (`reports.wire_list(grouped=True)`): sorted by size, then type, with a Subtotal row per group (wires, drawn length) and a Total row; new column **Size/Type from** (layer / wire). Wire labels are unchanged. Export result window counts wires only.
- Tested (Qt-free): effective values, overrides, clash warning, save/load, grouped wire list. The dialogs and right-click entry are untested in the sandbox.

## 0.32.2 - Wire list separator unchanged
- 0.32.1 changed the "Other connections" separator to " | " because a spreadsheet split " ; ". The cause was the spreadsheet's own delimiter setting, so the original " ; " separator is back (no other change).

## 0.32.3 - Export All reports errors
- Export All stopped silently if one step raised. Each step now runs on its own; any that fail are listed (with the traceback under Show Details) at the end. Cause of the PDF / DXF not running in the reported case is not known yet.

## 0.32.4 - BOM export crash with units; DXF progress
- Cause of Export All skipping PDF / DXF: the BOM export wrote its file, then its summary did int("5 ea") on a BOM item quantity that has a unit and raised, so the results window never came and (before 0.32.3) the rest of Export All never ran. The summary now reads the number (`reports.qty_value`), counts placed parts separately from BOM item / addendum lines, and the missing-part-number total uses it too.
- DXF export shows the same progress window as PDF (one step per sheet).

## 0.32.5 - Error log
- `electro/errlog.py`: `electro_qt.log` in the current folder (else the home folder), rotating 1 MB x 2. Records a header line per start (version, Python, OS), uncaught exceptions (`sys.excepthook`, threads), Qt warnings / critical messages, and the handled errors that show a dialog: PDF / DXF export, Open DXF, Export All steps, failed scripts. **File > Error log...** shows the last 300 lines and the file path.
- Not every dialog message is logged (only the ones with a traceback above, plus anything uncaught); say if you want a particular one added.

## 0.33.0 - Update from GitHub releases
- `electro/updater.py` (Qt-free, tested): latest release from the GitHub API (`/repos/bdmfab/Electro_qt/releases/latest`: tag, notes, `.zip` asset or the source zipball), version compare, download with progress, `apply_zip` unpacking only `electro/ docs/ packaging/ tests/ run_electro.py requirements.txt pyproject.toml README.md` (top folder stripped, `..` and `blocks/ .venv/` etc. ignored), backup of replaced files to `update_backup_<version>.zip`. Refuses a zip without `electro/__init__.py`, or whose version is not newer.
- `ui/updateui.py`: quiet check 3 s after start, once a day (QSettings `updates/last`), "What's new" dialog (Update now / Open release page / Skip this version / Later), restart offer (after saving). File > Check for updates... and a "Check for updates at startup" switch. Frozen / packaged builds only get "Open release page".
- Needs a public repository (no token). Release tag must match `__version__`. The tagged code must have `electro/` at the repository root (or inside one top folder).
- Qt side and the real GitHub call are untested in the sandbox.

## 0.33.1 - Wire list columns
- Wire list export: removed **Length (in)** and **Size/Type from**. Columns now: Wire, Layer, Page, Zone, From, To, Other connections, Number mode, Size, Type. Subtotal / Total rows show the wire count only (no length). Still sorted by size, then type. (`reports.wire_list` rows follow `WIRE_HEADER`.)

## 0.33.2 - Update finds the program folder in the zip
- 0.33.0/0.33.1: "The release file contains version unknown". GitHub's source zip of a repository that keeps the program in a sub-folder (`electro_qt/electro/__init__.py`) was not recognised, because only a single top folder was stripped. `updater._prefix` now finds the folder holding `electro/__init__.py` wherever it is in the zip and installs relative to it. The message for a zip with no program in it is now its own ("no electro/__init__.py").
- A copy running 0.33.0 / 0.33.1 still has the old updater: install this version once by pasting the zip; later updates work from the app.

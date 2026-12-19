---
name: acrylic-engrave
description: Turn line art (PDF, SVG, PNG or JPG) into a CNC router piece with the VectorCraft MCP - open drag-engrave lines for a diamond drag engraver plus one closed cutout profile with a nub for an edge-lit LED base, sized to the end mill and fitted to a 6in box, exported as an SVG at 96 units per inch for Carbide Create (or any CAM that imports SVG at 96 DPI). Use when someone wants an engraved acrylic night light, an edge-lit sign or any engrave-and-cut-out piece from a drawing or coloring page.
argument-hint: "[artwork path]"
---

# CNC engrave + cutout prep (VectorCraft → Carbide Create)

Prepares line art for a CNC router: open engraving lines for a diamond drag engraver (0.002–0.005" tip) and one closed cutout profile sized for the chosen end mill, with a nub that fits an edge-lit LED base. Output is an SVG for Carbide Create plus the editable .vectorcraft file.

Requires the VectorCraft MCP server (tools named `...vectorcraft__...`) running on the user's computer. If those tools are missing, say so and stop. Artwork: $ARGUMENTS

The end mill choices below are common flat end mills (1/4in, 1/8in, 1/16in, 1/32in); use the user's own bit if they name another, with R = its radius + 0.005in. The drag engraver never cuts a profile, so only its tip matters.

CAM: the steps and checks name Carbide Create, the reference CAM. Any CAM that imports unitless SVG at 96 DPI works the same way (Inkscape-made files are 96 DPI too); if the user's CAM reads the `width`/`height` units instead, the converted file is still right.

## 1. Ask for the settings first
Before any work, ask with AskUserQuestion in ONE call (four questions). Skip any question the user already answered in their request, and don't ask again within the same project.

1. **End mill for the cutout** (choice, header "End mill"): 1/8" (Recommended) · 1/16" · 1/32" · 1/4"
2. **Offset from the artwork** (number, header "Offset", unit "in", min 0.03, max 0.5, step 0.01, defaultValue 0.15)
3. **Nub width** (number, header "Nub width", unit "in", min 0.5, max 6, step 0.05, defaultValue 2.75)
4. **Nub height**: how far it sticks out below the piece (number, header "Nub height", unit "in", min 0.1, max 2, step 0.05, defaultValue 0.75)

If AskUserQuestion is unavailable (scheduled or unattended run), use the defaults and say so at the top of the reply.

Then state the settings back in one line before starting.

## 2. Derived values (VectorCraft works in points: 72 pt = 1"; the export is converted to 96/in in step 10)
Always use these 72-per-inch values, even when the input is a 96-px SVG (VectorCraft opens px as pt): step 4b rescales the art to the box anyway, and step 10 converts once. Never build at 96 per inch and then also run step 10.

- Clearance radius `R` = bit radius + 0.005" margin:

| End mill | R (in) | R (pt) |
|---|---|---|
| 1/32" | 0.0206 | 1.49 |
| 1/16" | 0.0363 | 2.61 |
| 1/8" | 0.0675 | 4.86 |
| 1/4" | 0.130 | 9.36 |

- Offset `O` pt = offset in × 72
- Nub `W` pt = width × 72; `H` pt = height × 72
- Outside fillet `F` = 4.5 pt (1/16"); fixed unless the user asks otherwise
- Fit box `B` = 432 pt (6" × 6"): the artwork plus its offset must fit inside it; the nub hangs below it
- Simplify: addon.cleanup.simplify tolerance 11 (≈0.003" max deviation), protectCorners true

Sanity checks, reported before cutting rather than silently changed:
- 1/4" bit: the clearance pass fills every gap narrower than ~0.26", so fingers and small notches become one blob. Say so.
- Offset smaller than R: fine, but small details sit very close to the cut edge.
- Nub width wider than the piece's bounding box, or the joint to the nub narrower than ~W/2: flag it.
- The piece is always scaled to fill the 6" box (step 4b), up or down. Say the scale factor; if it is above ~1.5 for traced art, warn that trace jaggedness grows with it.
- Build at the final size; tell the user not to scale in Carbide Create, since that changes the offset and nub size.

## 3. File layout
Everything for one piece lives in one project folder of the user's choice, `<projects>/<project-slug>/`. One piece (one cut profile) per project folder: if the art holds several pieces, split them into one folder each. Rebuilds and fixes overwrite `output/<slug>.svg` / `.vectorcraft` in place; never leave `_v2`, `_fast`, `_cc` or similar copies beside them (keep history in a synced folder or git instead).
- `input/`: original artwork and any reference screenshot showing which part to keep
- `output/<slug>.svg` and `output/<slug>.vectorcraft`
- `output/settings.txt`: the end mill, offset, nub size, fit scale factor, final size, and engraving path count before → after step 11, so the piece can be rebuilt

Ask where the projects live if it isn't clear from the conversation. Copy the inputs into `input/` and open them in VectorCraft from there, so the project folder holds everything needed to rebuild the piece.

## 4. Steps
1. **Open** the input with `open_file`, then `command_run` `view.fitAll`. The user may be watching the VectorCraft window, and its zoom doesn't follow the art, so fit the view again after any step that moves or rescales the art (4b, and the nub).
   - Vector PDF / SVG / AI: comes in as editable paths. Check with `inspect_document` (depth 0, then kind Path). Go to step 2.
   - PNG / JPG (bitmap): trace it first (step 1b).
   - A PDF that holds only an embedded image (Image and no paths in `inspect_document`): trace it too.
1b. **Bitmap trace (object → nodes).** Select the image and run `imageTrace.makeAndExpand` with params {mode: "blackAndWhite", threshold: 128, ignoreWhite: true, fills: false, strokes: true, strokeWidth: 10, noise: 8, paths: 50, corners: 75}. `strokes: true` without fills gives single center lines, which the drag engraver needs; wider dark areas come out as stroked outlines. Check with `render_preview`:
   - Faint or broken lines: raise threshold (e.g. 160); retrace.
   - Doubled lines: raise strokeWidth to just above the image's line thickness in px.
   - Speckles: raise noise, then delete leftovers with `document.find` {maxArea: small, select: true} + `edit.clear`, and `select.object.strayPoints`.
   - Images over ~1500 px on a side trace slowly; under ~800 px trace badly. Say so and suggest a larger source.
2. **Isolate the subject.** Map the reference screenshot to document coordinates. `document.find` {kind: Path, within: [x,y,w,h], select: true} on a generous box, then `select.inverse` + `edit.clear`. Remove leftovers (other figures, background, frame, watermark text) with further `within` / `intersects` finds. `render_preview` after every pass; inspect the bounds of any ambiguous path before deleting.
3. **Keep engraving lines open.** Do NOT close open paths: a drag engraver follows each path as one line; closing adds stray chords and outlining doubles every line.
4. **Silhouette.** `select.all` → `edit.duplicate` → `object.path.outlineStroke` → `object.pathfinder.unite`. `object.compoundPath.release` the result, keep the one path with the largest area (`document.find` minArea), `edit.clear` the rest (the released holes). **Exception, separate islands** (lettering or parts that don't touch the figure, which the offset should merge in): instead release the compound and `object.pathfinder.unite` the released pieces (filling holes, keeping islands), then in step 5 release again, offset each piece +(O + R), unite, and offset −R on the single result. offsetPath refuses compounds of a few hundred members ("too complex").
4b. **Fit to the 6" × 6" box** (before the offset and the nub). Read the silhouette's bounds `w × h` pt. Scale factor `s = min((B − 2·O) / w, (B − 2·O) / h)`, so silhouette + offset on every side fills the box in its limiting direction. Select the silhouette and all engraving lines together and scale them uniformly by `s` about the silhouette's bbox center (`transform`, or the scale command from `command_list`; uniform, no stroke or corner scaling needed). Don't combine a move with the scale in one `transform` call: it applies the move first, so the art lands off target; scale, then move, and check the bounds. Scale before offsetting so `O`, `R` and the nub stay true inches. Then `view.fitAll`, so the window shows the whole piece at its new size.
5. **Offset with tool clearance** (closing): `object.path.offsetPath` +(O + R), round joins; then −R on the result. Delete the silhouette and the intermediate. Check the outline's bounds are ≤ B × B with one side within ~1 pt of B; if a side is over B, undo to 4b, multiply `s` by B / that side, and redo.
6. **Nub.** `shape.rectangle` W wide, centered on the outline's bbox center; bottom = outline bottom + H; extend its top max(25 pt, 2R) up into the outline so it overlaps. If the subject touches the bottom in more than one place (e.g. two feet), add a bridge rectangle spanning all of them down into the nub so the joint is solid, not a thin neck. `object.pathfinder.unite` all of them.
6b. **Reference box.** Draw a `shape.rectangle` exactly B × B: centered horizontally on the outline, bottom edge on the outline's bottom (where the nub starts), so the outline sits inside it and only the nub hangs below. No fill, blue stroke (#0000ff), name it `6in-box`, and keep it out of every pathfinder/offset/simplify selection.
7. **Clean corners.** Closing again (+R then −R) so every inside corner admits the bit; then opening (−F then +F) to fillet every outside corner. Delete intermediates; check the bounds still give the nub exactly W wide and H protruding, and the outline (nub excluded) still inside `6in-box`. If the result is a compound path (a gap closed by the bridge), release it and delete the inner pieces so the cut is one outer profile. Then `artboard.fitToArt` so the exported viewBox holds the whole piece.
8. **Simplify** the cut profile only: `addon.cleanup.simplify` {ids, tolerance: 11, protectCorners: true}. Leave the engraving lines alone (for traced art, a light simplify at tolerance 5 is fine if the trace is jagged).
9. **Style + save.** Cut profile: no fill, red stroke; engraving lines stay black. `6in-box` stays blue. `save_file` to `output/<slug>.vectorcraft`, `export` SVG to `output/<slug>.svg`, and write `output/settings.txt`.
10. **Fix the SVG units for Carbide Create (required).** VectorCraft writes unitless coordinates in points (72 per inch); Carbide Create reads unitless SVG at 96 per inch, so the import comes in at 75 % (a 2.75" nub becomes 2.06"). Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/svg_pt_to_cc.py" output/<slug>.svg`: it scales all geometry by 96/72 and writes width/height in inches. Its first line should then show `width="…in"` and a viewBox 4/3 the artboard size. Skip only if the export was already converted (the script detects `data-cc-scaled` and leaves it).
11. **Cut pen lifts (required).** Every separate engraving path costs one retract + plunge, which on a drag engraver takes longer than the engraving; a bitmap trace splits lines at every junction (one traced coloring page: 1,704 paths, 78 % of ends touching another end). Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/svg_engrave_optimize.py" output/<slug>.svg output/<slug>.svg --join 0.01 --min 0.02 --upi 96` after step 10. It joins black paths whose ends are within 0.01", drops black specks under 0.02", merges black `<line>`/`<polyline>` into paths, and orders them nearest-first to cut travel; red and blue paths are copied unchanged. Report the before → after path count it prints (that page: 1,726 → 679, ≈ 2.4× faster engraving in Carbide Create). If fine detail matters (dots, small eyes), rerun with `--min 0`.

Use `command_batch` with `atomic: true` and a label for each stage so each is one undo step, and `$N.ids` to chain offset results.

## 5. Hand-off notes for the user
Run `view.fitAll` once more, so the window ends on the finished piece.
- Import the SVG into Carbide Create without scaling; check the nub measures W and the blue box measures 6" × 6" (if not, the units fix in step 10 was skipped).
- Blue `6in-box` is a reference only: give it no toolpath (or delete it in Carbide Create).
- Engraving time is mostly lifts: a lower Retract height in Carbide Create's Job Setup (e.g. 0.1" instead of 0.25", if clamps allow) and a faster plunge rate on the drag-engrave toolpath (it doesn't cut on the way down) shorten it further.
- Black lines: Contour, No Offset, drag engraver. Red profile: Contour, Outside, the chosen end mill, climb finishing pass; tabs on the sides, never on the nub's bottom edge.
- Report the fit scale factor, the final piece size (outline W × H, plus the nub), the settings used, and anything that looked fragile (thin necks, near-touching features, detail lost to a large bit).

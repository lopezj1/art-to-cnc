---
name: layered-sign
description: Turn a flat-color image (PNG, JPG or a color SVG) into a stacked, layered wooden sign for a CNC router with the VectorCraft MCP - trace it by color, map the tones to a chosen number of stacked layers inside a circle or rectangle of a chosen size, add same-thickness inlays where a tone sits beside a layer, make every contour reachable by the end mill so mating pieces fit, then export one SVG per layer at 96 units per inch for Carbide Create. Use when someone wants a layered, stacked or multi-layer wood sign or plaque cut from artwork.
argument-hint: "[image path]"
---

# layered-sign: artwork to a stacked wooden sign

Traces flat-color art in the user's open VectorCraft window, splits it into pieces that stack
on a base, smooths every edge to the bit and exports one cut file per layer. Artwork: $ARGUMENTS

## 0. Preconditions

- **The VectorCraft MCP is connected** (tools named `...vectorcraft__...`). Call
  `inspect_document`: a reply, even "no document open", confirms it; a connection error means
  stop and say VectorCraft isn't reachable. Say which one you saw.
- **Flat-color art traces well; photos don't.** Gradients and photos give dozens of tones and
  ragged edges. Say so up front and suggest a posterized or vector source.
- The bit is the user's: the choices below are common flat end mills. For another size,
  R = its radius + 0.0125in. Check it fits a collet they have.
- **Keep the whole sign in view.** The user may be watching the VectorCraft window, and its
  zoom doesn't follow the art: after the scale in step 4 the canvas would show only a corner
  of the outline. Run `command_run` `view.fitArtboard` at the points the steps name, and
  after anything else that moves the art out of view.
- CAM: the steps name Carbide Create, the reference CAM. Any CAM that imports unitless SVG at
  96 DPI works the same way.

## 1. Ask for the settings first

One AskUserQuestion call; skip anything the request already answered:

1. **Outline** (header "Outline"): Circle (Recommended) · Rectangle · Follow the art's own edge
2. **Size** (header "Size"): outside diameter for a circle, W × H for a rectangle, the longest
   side otherwise, in inches. Offer the common ones (12", 18", 24") as options.
3. **Stacked layers** (header "Layers"): how many levels of wood stack on each other,
   counting the base: 2 · 3 (Recommended) · 4 · 5. Each level is one board thickness; more
   levels means a deeper sign and more glue-ups.
4. **End mill** (header "End mill"): 1/8" (Recommended) · 1/4" · 1/16".

Then ask, only if relevant after the trace (step 3): the depth order of the tones, which tones
merge into one level, which tone becomes a same-height **inlay** (a river, a lake, a road that
should sit flush with its neighbours instead of being a hole), and where text will go (keep
that area plain on the base). Unattended: use the recommended choices and say so at the top.

State the settings back in one line.

## 2. Derived values (VectorCraft works in points, 72 pt = 1")

- Size `D` pt = inches × 72 (24" circle → 1728 pt).
- Tool clearance radius `R` = bit radius + 0.0125": 1/8" → 0.075" = **5.4 pt**; 1/16" →
  0.044" = 3.15 pt; 1/4" → 0.1375" = 9.9 pt. Features narrower than 2R disappear; say which.
- Inlay clearance `C` = 0.005" = 0.36 pt per side (slip fit). Offer 0.003–0.010".
- Build at final size; tell the user not to scale in Carbide Create.

## 3. Trace by color

1. `open_file` the image (a bitmap opens as one Image object; an SVG with fills can skip to 4),
   then `view.fitArtboard`.
2. `command_run` `imageTrace.make` with the settings nested inside `params` (settings beside
   `id` instead of inside `params` are ignored and the default preset traces): params {mode: "color", palette: "limited", colors: 10, paths: 60,
   corners: 30, noise: 25, method: "abutting", ignoreWhite: true, fills: true, strokes: false}.
   `colors` is a ceiling: VectorCraft merges tones that look alike, and the reply's `colors`
   is how many it found. `render_preview` and compare with the source; if two tones the user
   wants apart merged, retrace with `palette: "fullTone"` and a higher `colorDetail`.
3. `imageTrace.expand` {byColor: true}: one group per color, named `#rrggbb`. Delete the
   "Seam Fills" clip group and slivers along the image edge (paths a pixel or two wide,
   found in `inspect_document`). `object.ungroup` the trace.
4. Show the tones to the user (the render plus the group names) and agree the **depth order**,
   far to near (sky, far hills, … , foreground), and how they map to the chosen levels.

## 4. Outline and scale

- **Circle:** the art's circle is often slightly oval. Read the trace's bounds; scale X (or Y)
  so width = height about the center. Then find the largest true circle inside the trace: draw
  a test ellipse, put a united copy of all tones in front, `object.pathfinder.minusFront`
  {ids: [circle, union]}. "Empty result" means the circle is fully covered; grow it until it
  isn't, then step back. Losing a point or two of rim beats a jagged edge on every layer.
- **Rectangle:** the same test with a rectangle; **Follow the art:** the union of all tones is
  the outline (smooth it in step 6 like any piece).
- Scale everything (outline and tones) uniformly about the outline's center so the outline is
  `D`, move it to the origin, and `artboard.setProps` the artboard to the outline's size.
  Scale and move in two separate calls: `transform` with both applies the move before the
  scale, so the art lands off the artboard. Check the outline's bounds after each.
- Then `view.fitArtboard`, so the window shows the whole sign at its new size.

## 5. Build the layers

Stacked pieces are **cumulative**: the piece for level k is the union of every tone at depth
k or nearer, intersected with the outline, so each piece sits on the one below and only its
edge shows. The base (level 1) is the outline itself.

- For each level: `edit.duplicate` its tones → `object.pathfinder.unite` → duplicate the
  outline → `object.pathfinder.intersect`. Chain with `command_batch` and `$N.ids`.
- One VectorCraft layer per piece (`layer.new` {name, top: true} then
  `object.arrange.sendToCurrentLayer`). A new layer does not become the current layer, and
  selecting an object switches the current layer to that object's layer, so run
  `layer.setCurrent` {id: layer} after the selection and right before each
  `sendToCurrentLayer`, then check with `inspect_document`. Name the layers `L1 Base`, `L2 …`, bottom to top; keep the trace
  on a hidden reference layer. Fill each piece with its tone so the preview reads as the sign.
- **Inlay** (a tone that sits between pieces of level k at the same height): inlay = outline
  minus the level-k piece minus everything shallower that shouldn't fill. Where the inlay
  region opens into another area (a river running up into the sky), **cap it**: draw a thin
  band from inside one neighbouring piece to inside the other, `minusFront` it, then
  `object.compoundPath.release` and delete the parts that aren't the inlay. Render a zoomed
  artboard (`artboard.new` over the area, `render_preview` {artboard}) to place the cap; delete
  that artboard afterwards, then `view.fitArtboard` on the sign's artboard again.

## 6. Make every contour reachable by the bit

Every piece is cut with an outside contour, so its **concave** corners need radius ≥ the bit
radius. A piece's convex corners are fine on its own, but where an inlay mates with it, its
convex corners become the inlay's concave corners. `object.path.offsetPath` acts on the
selection: `select.set` first, round joins, and delete intermediates.

- **Pieces an inlay mates with:** open then close: −R, +R, +R, −R.
- **Free-standing pieces on top** (trees, foreground): close only (+R, −R), then intersect with
  the smoothed piece below so they never overhang it. Sharp outer tips survive (an outside
  contour cuts them); notches narrower than the bit are filled.
- **Inlays:** build them from the smoothed neighbour (step 5), then inset by `C` (offset −C).
- Base outline: a circle or rounded rectangle needs nothing.

## 7. Prove it in VectorCraft

Each check is "this pathfinder result is empty"; an empty result is the pass:

- **Bit reaches every inside corner:** re-close the piece (+R, −R) and `minusFront` the
  original from it. For a mating piece also re-open it (−R, +R) and `minusFront` it from the
  original. A leftover sliver is a spot the bit can't reach: report its size and position.
- **Inlay doesn't interfere:** `object.pathfinder.intersect` the inlay with its neighbour.
- **Top pieces sit on the piece below:** `minusFront` the piece below (in front) from the top
  piece. Pathfinder follows stacking order, so move both copies into one layer first
  (`object.arrange.sendToCurrentLayer`, `sendToBack`, `bringToFront`).

Delete every test object afterwards, and delete any scratch layer you made for the checks with
`layer.delete` {id} (`edit.clear` removes the objects but leaves the empty layer, which then
shows up in the export).

## 8. Export

- Project folder: the user's choice, laid out as `<project>/input` (the original art) and
  `<project>/output`. Rebuilds overwrite in place; no `_v2` copies.
- `save_file` `output/<slug>.vectorcraft`. `export` SVG with options {units: "in"} to
  `output/<slug>.svg` (all layers, one group each), then one file per piece in
  `output/layers/` (hide the other layers for each export; hidden layers are left out).
  Restore layer visibility afterwards.
- **96 units per inch:** VectorCraft writes coordinates in points; Carbide Create reads
  unitless SVG at 96 per inch. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/svg_pt_to_cc.py" <file>` on
  every exported SVG. Check the root then reads `width="…in"` and a viewBox 4/3 the
  artboard (24" → `0 0 2304 2304`).
- Write `output/settings.txt`: source, trace settings, tones found, outline and size, bit and
  R, inlay clearance, the layer table (level, name, color, what it is) and the check results.

## 9. Hand-off

Run `view.fitArtboard` once more, so the window ends on the finished sign.

- A table of pieces: level, name, number of parts, board it's cut from.
- Every piece: Contour, Outside, the chosen bit, tabs where they won't show; inlays and the
  pieces they mate with come from the same board thickness.
- What changed for the bit: details lost (narrow channels, branch serrations), any slivers
  the checks reported, corners rounded at the rim.
- Where the text goes (the plain area left on the base) if the user mentioned one.

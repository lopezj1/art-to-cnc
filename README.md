# art-to-cnc

A Claude Code plugin that turns artwork into CNC cut files with VectorCraft
through its MCP server. It works with any CNC router: you pick the end mill and every contour
is sized to it. Exports are SVG at 96 units per inch, which Carbide Create (the reference CAM)
and any importer that assumes 96 DPI read at true size.

| Skill | Use it for |
|---|---|
| `acrylic-engrave` | Line art (PDF, SVG, PNG, JPG) to an engraved, cut-out piece such as an edge-lit acrylic night light: open drag-engrave lines plus one cutout with a nub for an LED base, fitted to a 6in box |
| `layered-sign` | Flat-color art to a stacked, layered wooden sign: one piece per level, same-height inlays, one cut file per layer |

Claude picks a skill from what you ask ("make a layered sign from this", "turn this coloring
page into an acrylic night light"). You can also call one directly:
`/art-to-cnc:layered-sign art.png`, `/art-to-cnc:acrylic-engrave drawing.pdf`.

## Install

In Claude Code (CLI, desktop or IDE):

```
/plugin marketplace add lopezj1/art-to-cnc
/plugin install art-to-cnc@art-to-cnc
```

Update later with `/plugin marketplace update art-to-cnc`. The plugin sets no `version`, so an
update follows the latest commit.

## Requirements

- **VectorCraft** running, with its MCP server connected to Claude Code (tools named
  `…vectorcraft__…`). Without it the skills say so and stop.
- **Python 3** (standard library only) for the SVG scripts the skills run after export:
  - `scripts/svg_pt_to_cc.py`: VectorCraft writes coordinates in points (72 per inch); this
    rescales them to 96 per inch and writes the size in inches, so the import is true size.
  - `scripts/svg_engrave_optimize.py`: joins touching engraving fragments, drops specks and
    orders paths nearest-first, which cuts retracts on a drag engraver.

  Both run on their own too: `python scripts/svg_pt_to_cc.py in.svg [out.svg]`,
  `python scripts/svg_engrave_optimize.py in.svg out.svg --join 0.01 --min 0.02 --upi 96`.

## The skills

### `acrylic-engrave`

Asks for the end mill, the offset from the art, and the nub's width and height. It traces a
bitmap to single centre lines (or uses vector art as it is), isolates the subject, keeps the
engraving lines open for a diamond drag engraver, builds a silhouette, fits it to a 6in box,
offsets it by the art offset plus the bit's clearance, adds the nub for an edge-lit LED base
and cleans every inside corner for the bit. The export is converted to 96 units per inch for
Carbide Create, and `svg_engrave_optimize.py` joins touching line fragments and reorders them,
which cuts the retract-and-plunge count (one traced coloring page: 1,726 → 679 paths).

### `layered-sign`

Asks for the outline (circle, rectangle or the art's own edge), its size (outside diameter
for a circle), the number of stacked layers and the end mill. It traces the art by color in
VectorCraft, agrees the depth order of the tones with you and builds one piece per level as
the union of every tone at that depth or nearer, clipped to a true outline fitted inside the
traced edge. A tone that should sit flush beside a layer (a river between two hills) becomes
a capped inlay cut from the same board, inset 0.005in for a slip fit. Every piece is smoothed
by the bit radius plus 0.0125in: open then close where an inlay mates, close only for pieces
on top, which are also clipped to the piece below. Each rule is then proven with VectorCraft's
own pathfinder (a re-smoothed copy minus the piece is empty, the inlay and its neighbour don't
intersect). It exports the whole sign plus one SVG per layer, converted to 96 units per inch
for Carbide Create, and a `settings.txt` to rebuild it.

## Development

- Layout: `.claude-plugin/plugin.json` (the plugin) and `marketplace.json` (one entry,
  `"source": "./"`: this repo is only the plugin), `skills/<name>/SKILL.md`, and the shared
  `scripts/`, which skills call as `${CLAUDE_PLUGIN_ROOT}/scripts/…`.
- `python -m unittest discover -s tests` checks the manifests, the skill frontmatter, that
  every `${CLAUDE_PLUGIN_ROOT}/…` path a skill names exists, and runs both scripts on a
  sample SVG. With the Claude Code CLI installed, `claude plugin validate .` is the full check.
- Try local changes with `claude --plugin-dir .`, or `/plugin marketplace add .` from the
  checkout.
- Keep the skills machine-agnostic: the bit and the CAM are the user's, never one shop's.

## License

MIT, see [LICENSE](LICENSE).

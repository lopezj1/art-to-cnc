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

### Claude Desktop: upload the plugin

Where Claude Desktop offers **Upload a plugin** in place of the `/plugin` commands, upload a
zip of the plugin instead. Build it from a checkout:

```powershell
git archive --format=zip -o art-to-cnc.zip HEAD .claude-plugin skills scripts LICENSE README.md
```

Then, in the Plugins page, choose **Upload a plugin**, drop `art-to-cnc.zip` on the box and click
**Upload**. The zip has `.claude-plugin/plugin.json` at its root, which is what the upload
expects. Don't upload a single `SKILL.md`: the skills need the plugin's `scripts/` folder.
To update, build a new zip from the latest commit and upload it again.

## Requirements

- **VectorCraft** running, with its MCP server connected to Claude Code (tools named
  `…vectorcraft__…`). Without it the skills say so and stop. Setup is below in
  [Connect VectorCraft](#connect-vectorcraft).
- **Python 3** (standard library only) for the SVG scripts the skills run after export:
  - `scripts/svg_pt_to_cc.py`: VectorCraft writes coordinates in points (72 per inch); this
    rescales them to 96 per inch and writes the size in inches, so the import is true size.
  - `scripts/svg_engrave_optimize.py`: joins touching engraving fragments, drops specks and
    orders paths nearest-first, which cuts retracts on a drag engraver.

  Both run on their own too: `python scripts/svg_pt_to_cc.py in.svg [out.svg]`,
  `python scripts/svg_engrave_optimize.py in.svg out.svg --join 0.01 --min 0.02 --upi 96`.

## Connect VectorCraft

[VectorCraft](https://github.com/storytold/vectorcraft) ships an MCP server: its command-line
tool, `vectorcraft-cli mcp`, connects to the open VectorCraft window over a local port protected
by a token file. Claude Code starts that tool and gets VectorCraft's tools; you watch the paths
change in the window.

### Windows

Tested with VectorCraft 0.25.3 on Windows 11. Run these in PowerShell; no admin prompt is needed.

**1. Install VectorCraft.** The app and its command-line tool go in
`C:\Program Files\ArtCraft\VectorCraft\`.

```powershell
winget install --id ArtCraft.VectorCraft --exact
& "C:\Program Files\ArtCraft\VectorCraft\vectorcraft-cli.exe" --version
```

**2. Create the control token**, a random password file only your account can read. VectorCraft
refuses to start if anyone else (even Administrators) can read it, hence `icacls`.

```powershell
New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\VectorCraft" | Out-Null
-join ((1..64) | % { '{0:x}' -f (Get-Random -Max 16) }) | Set-Content -NoNewline "$env:LOCALAPPDATA\VectorCraft\control-token"
icacls "$env:LOCALAPPDATA\VectorCraft\control-token" /inheritance:r /grant:r "${env:USERNAME}:F"
icacls "$env:LOCALAPPDATA\VectorCraft\control-token"   # should list only your account, (F)
```

**3. Turn on the control channel for every launch.** The taskbar shortcut can't be edited, so use
user environment variables, then sign out of Windows and back in.

```powershell
setx VECTORCRAFT_CONTROL_PORT 7979
setx VECTORCRAFT_CONTROL_TOKEN_FILE "%LOCALAPPDATA%\VectorCraft\control-token"
```

After signing back in, open VectorCraft and check the channel is listening on 7979:

```powershell
Select-String "control channel" "$env:APPDATA\VectorCraft\logs\vectorcraft.log" | Select-Object -Last 1
```

**4. Add the server to Claude Code**, for all your projects (`--scope user`). Keep
`--transport stdio` between `--env` and the name, or the name is read as another variable.

```powershell
claude mcp add --scope user --env VECTORCRAFT_CONTROL_TOKEN_FILE="$env:LOCALAPPDATA\VectorCraft\control-token" --transport stdio vectorcraft -- "C:\Program Files\ArtCraft\VectorCraft\vectorcraft-cli.exe" mcp --connect 127.0.0.1:7979
```

With VectorCraft open, `claude mcp list` should show `vectorcraft` as connected, and `/mcp` inside
a session lists its tools. The desktop app's Code tab runs Claude Code, so it should pick up the
same user-scope server; check `/mcp` there too.

**5. Optional: test the server without Claude** (VectorCraft must be open):

```powershell
$env:VECTORCRAFT_CONTROL_TOKEN_FILE = "$env:LOCALAPPDATA\VectorCraft\control-token"
'{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"test","version":"0"}}}' |
  & "C:\Program Files\ArtCraft\VectorCraft\vectorcraft-cli.exe" mcp --connect 127.0.0.1:7979
```

**Gotchas**

- If VectorCraft won't open after step 2, the token file is readable by someone else. Rerun the
  `icacls` line.
- Open VectorCraft before starting Claude Code. If the server shows as failed, start a new session
  once the window is open.
- Claude Code and Claude Desktop's chat keep separate server lists. A server added to
  `claude_desktop_config.json` (Desktop chat) doesn't reach the plugin's skills; use step 4.

### Claude Desktop chat (without the plugin)

To use VectorCraft in an ordinary Claude Desktop chat, add it under **Settings → Developer → Edit
Config**, keeping any servers already there. Print the entry with:

```powershell
@{ mcpServers = @{ vectorcraft = @{
    command = "C:\Program Files\ArtCraft\VectorCraft\vectorcraft-cli.exe"
    args    = @("mcp", "--connect", "127.0.0.1:7979")
    env     = @{ VECTORCRAFT_CONTROL_TOKEN_FILE = "$env:LOCALAPPDATA\VectorCraft\control-token" }
} } } | ConvertTo-Json -Depth 5
```

Use the Edit Config button: the Microsoft Store version keeps several config copies and only one is
read. Open VectorCraft first, fully quit Claude from the tray icon, reopen it, and check that
`vectorcraft` is running under Settings → Developer. The skills in this plugin run in Claude Code,
not in chat.

### macOS and Linux

Not written up yet. The same four pieces apply: install VectorCraft, create a token file only
you can read (`chmod 600`), set `VECTORCRAFT_CONTROL_PORT` and `VECTORCRAFT_CONTROL_TOKEN_FILE`
for the app, and run step 4's `claude mcp add` with your `vectorcraft-cli` path and token path.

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
